"""OCR par l'IA du lab (chantier « modal-ia », I4) et retrait du coffre de clé Mistral.

`POST /api/ocr/` passe par `api.lab_ai.ocr` avec le jeton de l'utilisateur connecté
(c'est son compte Modal qui paie). Le client commun s'exécute réellement : seul
`requests.post` du module `api.lab_ai` est remplacé par un aiguilleur (`FauxIA`) qui
joue Keycloak (compte de service), oauth-hub (remise de la clé) et Modal (`/v1/ocr`).
Les jetons Keycloak de l'utilisateur passent par la vraie classe d'authentification
(socle) ; tout autre appel réseau tomberait sur le faux réseau du socle, qui le refuse.
"""
import base64
import json
from unittest import mock

import requests
from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase, override_settings
from rest_framework.test import APIClient

from api import lab_ai

from .socle import CLIENT, SocleTestCase, jeton

PDF = b'%PDF-1.4 un petit document'
PNG = b'\x89PNG\r\n\x1a\n une image'
JPEG = b'\xff\xd8\xff\xe0 une photo'

HUB = 'http://faux-hub:8000'
KC_TOKEN = 'http://faux-keycloak:8080/realms/ssolab/protocol/openid-connect/token'
MODAL = 'https://faux--tdfc-ocr.modal.run'
URL_CLE = f'{HUB}/api/ai/{CLIENT}/key'
MANAGE_URL = f'/oauth-hub/ai?app={CLIENT}'
KEYS_URL = '/oauth-hub/keys'
CLE_MODAL = 'ws-SECRET-modal-0123'
ID_MODAL = 'wk-ID-modal'
SECRET_SERVICE_IA = 'secret-du-compte-de-service-ia'
# Tout ce qui ne doit jamais sortir dans une réponse de l'API ni dans le journal.
SECRETS = (CLE_MODAL, ID_MODAL, SECRET_SERVICE_IA, HUB, MODAL, 'modal.run', 'faux-hub')

REGLAGES_IA = dict(
    LAB_AI_APP=CLIENT,
    LAB_AI_OAUTH_HUB_URL=HUB,
    LAB_AI_SERVICE_CLIENT_ID=f'{CLIENT}-admin',
    LAB_AI_SERVICE_CLIENT_SECRET=SECRET_SERVICE_IA,
    LAB_AI_KEYCLOAK_TOKEN_URL=KC_TOKEN,
    # 0 : un 503 de Modal devient aussitôt `warming`, sans attente.
    LAB_AI_WAIT_S=0,
    LAB_AI_TIMEOUT_S=5,
)


class Rep:
    """Réponse `requests` minimale."""

    def __init__(self, status, corps=None, brut=None):
        self.status_code = status
        self._corps = corps
        self._brut = brut

    def json(self):
        if self._brut is not None:
            return json.loads(self._brut)
        if self._corps is None:
            raise ValueError('pas de JSON')
        return self._corps


def cle_ok(endpoints=None):
    return Rep(200, {'app': CLIENT, 'auth_scheme': 'modal-proxy', 'key_id': ID_MODAL,
                     'key_secret': CLE_MODAL, 'endpoints': endpoints or {'ocr': MODAL}})


def hub_409(code, state=None):
    return Rep(409, {'code': code, 'detail': 'phrase du hub', 'state': state, 'manage_url': '/oauth-hub/ai'})


def ocr_ok(markdown='# Titre\n\nTexte lu.', pages=2):
    return Rep(200, {'markdown': markdown, 'pages': pages})


class FauxIA:
    """Remplace `api.lab_ai.requests.post`. Une file de réponses par cible ;
    la dernière réponse d'une file est rejouée indéfiniment."""

    def __init__(self, hub=None, modal=None):
        self.files = {'hub': list(hub or [cle_ok()]), 'modal': list(modal or [ocr_ok()]),
                      'keycloak': [Rep(200, {'access_token': 'jeton-du-service', 'expires_in': 300})]}
        self.appels = []

    def __call__(self, url, **kw):
        cible = ('keycloak' if url == KC_TOKEN else 'hub' if url.startswith(HUB)
                 else 'modal' if url.startswith(MODAL) else None)
        self.appels.append((cible, url, kw))
        if cible is None:
            raise AssertionError(f'URL inattendue : {url}')
        file = self.files[cible]
        item = file.pop(0) if len(file) > 1 else file[0]
        if isinstance(item, BaseException):
            raise item
        return item

    def vers(self, cible):
        return [a for a in self.appels if a[0] == cible]


@override_settings(**REGLAGES_IA)
class OcrIATests(SocleTestCase):

    def setUp(self):
        super().setUp()
        lab_ai._forget_service_token()
        self.addCleanup(lab_ai._forget_service_token)
        self.ia = FauxIA()
        p = mock.patch('api.lab_ai.requests.post', side_effect=lambda url, **kw: self.ia(url, **kw))
        p.start()
        self.addCleanup(p.stop)

    def reseau_ia(self, **files):
        self.ia = FauxIA(**files)
        return self.ia

    # ── gestes ────────────────────────────────────────────────────────────────
    def ocr(self, client=None, contenu=PDF, mime='application/pdf', nom='doc.pdf', **extra):
        data = {'file': SimpleUploadedFile(nom, contenu, content_type=mime)}
        return (client or self.alice).post('/api/ocr/', data, format='multipart', **extra)

    def avec(self, tok):
        c = APIClient()
        c.credentials(HTTP_AUTHORIZATION=f'Bearer {tok}')
        return c

    def assertSansSecret(self, resp, journal=''):
        texte = resp.content.decode() + '\n' + journal
        for secret in SECRETS:
            self.assertNotIn(secret, texte)

    # ── succès ────────────────────────────────────────────────────────────────
    def test_ocr_pdf_paye_par_l_utilisateur_et_reponse_au_format_du_frontend(self):
        tok = jeton('alice@exemple.org', sub='sub-alice')
        resp = self.ocr(self.avec(tok))
        self.assertEqual(resp.status_code, 200, resp.content)
        # Forme attendue par le frontend (mistral-ocr.util.ts : OcrResponse) : inchangée.
        self.assertEqual(resp.json(), {'pages': [{'markdown': '# Titre\n\nTexte lu.', 'images': []}]})
        self.assertSansSecret(resp)

        # Qui paie : la clé est demandée avec le jeton EXACT du client, sans corps,
        # et sans passer par le compte de service.
        (_, url, kw), = self.ia.vers('hub')
        self.assertEqual(url, URL_CLE)
        self.assertEqual(kw['headers'], {'Authorization': f'Bearer {tok}'})
        self.assertNotIn('json', kw)
        self.assertFalse(kw['allow_redirects'])
        self.assertEqual(self.ia.vers('keycloak'), [])

        # Double Modal : POST /v1/ocr, document en base64, mime, clé de l'environnement.
        (_, url, kw), = self.ia.vers('modal')
        self.assertEqual(url, f'{MODAL}/v1/ocr')
        self.assertEqual(kw['headers'], {'Modal-Key': ID_MODAL, 'Modal-Secret': CLE_MODAL})
        self.assertEqual(kw['json'], {'document': base64.b64encode(PDF).decode(), 'mime': 'application/pdf'})
        self.assertFalse(kw['allow_redirects'])

    def test_png_et_jpeg_acceptes(self):
        for contenu, mime, nom in ((PNG, 'image/png', 'scan.png'), (JPEG, 'image/jpeg', 'photo.jpg')):
            with self.subTest(mime=mime):
                ia = self.reseau_ia()
                resp = self.ocr(contenu=contenu, mime=mime, nom=nom)
                self.assertEqual(resp.status_code, 200, resp.content)
                self.assertEqual(ia.vers('modal')[0][2]['json'],
                                 {'document': base64.b64encode(contenu).decode(), 'mime': mime})

    def test_cle_redemandee_a_chaque_appel(self):
        self.ocr()
        self.ocr()
        self.assertEqual(len(self.ia.vers('hub')), 2)

    # ── refus de l'app, avant tout appel au hub ───────────────────────────────
    def test_type_non_permis_400_sans_appel_au_hub(self):
        for mime in ('image/webp', 'image/gif', 'image/svg+xml', 'text/html', 'video/mp4',
                     'application/octet-stream', 'image/bmp', ''):
            with self.subTest(mime=mime):
                resp = self.ocr(mime=mime, nom='x')
                self.assertEqual(resp.status_code, 400)
                self.assertIn('error', resp.json())
        sans_fichier = self.alice.post('/api/ocr/', {}, format='multipart')
        self.assertEqual(sans_fichier.status_code, 400)
        self.assertEqual(self.ia.appels, [])

    def test_limite_par_defaut_20_mo(self):
        self.assertEqual(settings.OCR_MAX_OCTETS, 20 * 1024 * 1024)

    def test_au_dela_de_20_mo_413_sans_appel_au_hub(self):
        # Annonce (Content-Length) au-delà de 20 Mo + marge multipart : refus avant lecture.
        resp = self.ocr(CONTENT_LENGTH=str(20 * 1024 * 1024 + 70 * 1024))
        self.assertEqual(resp.status_code, 413)
        self.assertIn('error', resp.json())
        self.assertEqual(self.ia.appels, [])

    @override_settings(OCR_MAX_OCTETS=1000)
    def test_trop_gros_413_sans_appel_au_hub(self):
        # Au-delà de la limite + marge : refus avant lecture du corps.
        self.assertEqual(self.ocr(contenu=b'x' * (1000 + 70 * 1024)).status_code, 413)
        # Dans la marge, mais le fichier lui-même dépasse : refusé aussi.
        self.assertEqual(self.ocr(contenu=b'%PDF' + b'x' * 2000).status_code, 413)
        self.assertEqual(self.ia.appels, [])
        self.assertEqual(self.ocr(contenu=b'%PDF' + b'x' * 900).status_code, 200)

    def test_sans_jeton_ou_jeton_refuse_aucune_ia(self):
        for client in (APIClient(),
                       self.avec(jeton('alice@exemple.org', azp='admin-cli')),
                       self.avec(jeton('alice@exemple.org', azp='storage')),
                       self.avec(jeton('alice@exemple.org', ['amis']))):
            with self.subTest():
                self.assertIn(self.ocr(client).status_code, (401, 403))
        self.assertEqual(self.ia.appels, [])

    def test_route_de_saisie_de_cle_retiree(self):
        self.assertEqual(self.alice.get('/api/ocr-key/').status_code, 404)
        self.assertEqual(self.alice.put('/api/ocr-key/', {'mistral_key': 'x'}, format='json').status_code, 404)

    # ── erreurs de l'IA : réponse uniforme, jamais 500 ────────────────────────
    def test_ia_pas_activee_409_ai_not_ready_avec_lien(self):
        self.reseau_ia(hub=[hub_409('not_ready')])
        resp = self.ocr()
        self.assertEqual(resp.status_code, 409, resp.content)
        self.assertEqual(resp.json(), {'code': 'ai_not_ready', 'detail': lab_ai._ERRORS['not_ready'][1],
                                       'manage_url': MANAGE_URL,
                                       'manage_label': "Activer l'IA de cette application"})
        self.assertEqual(self.ia.vers('modal'), [])

    def test_ia_en_construction_409_etat_et_libelle_du_lien(self):
        # v7 : pendant la construction, l'app ne dit plus « pas activée ».
        self.reseau_ia(hub=[hub_409('not_ready', 'building')])
        resp = self.ocr()
        self.assertEqual(resp.status_code, 409, resp.content)
        corps = resp.json()
        self.assertEqual((corps['code'], corps['state'], corps['manage_url'], corps['manage_label']),
                         ('ai_not_ready', 'building', MANAGE_URL, 'Suivre la construction'))
        self.assertIn('en cours de construction', corps['detail'])
        self.assertEqual(self.ia.vers('modal'), [])

    def test_ia_en_echec_de_construction_409_etat_error(self):
        self.reseau_ia(hub=[hub_409('not_ready', 'error')])
        corps = self.ocr().json()
        self.assertEqual((corps['state'], corps['manage_label']), ('error', "Voir l'erreur et relancer"))

    def test_service_ocr_absent_de_l_activation_409_ai_not_ready(self):
        self.reseau_ia(hub=[cle_ok(endpoints={'chat': MODAL})])
        resp = self.ocr()
        self.assertEqual(resp.status_code, 409)
        self.assertEqual(resp.json()['code'], 'ai_not_ready')
        self.assertEqual(resp.json()['state'], 'outdated')
        self.assertEqual(self.ia.vers('modal'), [])

    def test_budget_atteint_409_avec_lien(self):
        self.reseau_ia(hub=[hub_409('budget_reached')])
        resp = self.ocr()
        self.assertEqual(resp.status_code, 409)
        # v7 : le remède est « Mes clés » (consommation), pas « Activer ».
        self.assertEqual(resp.json(), {'code': 'ai_budget', 'detail': lab_ai._ERRORS['budget'][1],
                                       'manage_url': KEYS_URL, 'manage_label': 'Voir ma consommation Modal'})

    def test_app_non_autorisee_403_sans_lien(self):
        self.reseau_ia(hub=[Rep(403, {'code': 'forbidden'})])
        resp = self.ocr()
        self.assertEqual(resp.status_code, 403)
        self.assertEqual(resp.json(), {'code': 'ai_not_allowed', 'detail': lab_ai._ERRORS['not_allowed'][1]})

    def test_modele_qui_demarre_503_ai_warming(self):
        self.reseau_ia(modal=[Rep(503)])
        resp = self.ocr()
        self.assertEqual(resp.status_code, 503)
        self.assertEqual(resp.json(), {'code': 'ai_warming', 'detail': lab_ai._ERRORS['warming'][1]})

    def test_aucune_500_ni_fuite_sur_panne_ou_reponse_imprevue(self):
        cas = {
            'hub illisible': dict(hub=[Rep(200, brut='pas du json')]),
            'hub 500': dict(hub=[Rep(500)]),
            'hub 302': dict(hub=[Rep(302)]),
            'hub injoignable': dict(hub=[requests.ConnectionError(f'échec vers {URL_CLE}')]),
            'hub 409 inconnu': dict(hub=[hub_409('autre')]),
            'modal illisible': dict(modal=[Rep(200, brut='<html>')]),
            'modal sans markdown': dict(modal=[Rep(200, {'pages': 1})]),
            'modal pages non entier': dict(modal=[Rep(200, {'markdown': 'x', 'pages': '2'})]),
            'modal liste': dict(modal=[Rep(200, ['x'])]),
            'modal 401': dict(modal=[Rep(401, {'detail': f'clé {CLE_MODAL} refusée'})]),
            'modal 413': dict(modal=[Rep(413)]),
            'modal 500': dict(modal=[Rep(500)]),
            'modal délai': dict(modal=[requests.Timeout(f'lent {MODAL}')]),
            'modal injoignable': dict(modal=[requests.ConnectionError(f'échec {MODAL}')]),
        }
        for nom, files in cas.items():
            with self.subTest(nom):
                self.reseau_ia(**files)
                with self.assertLogs('api.lab_ai', 'WARNING') as journal:
                    resp = self.ocr()
                self.assertIn(resp.status_code, (502, 504), resp.content)
                self.assertTrue(resp.json()['code'].startswith('ai_'))
                self.assertNotIn('manage_url', resp.json())
                self.assertSansSecret(resp, '\n'.join(journal.output))

    def test_erreur_imprevue_du_client_502_jamais_500(self):
        with mock.patch('api.views.lab_ai.ocr', side_effect=RuntimeError(f'boum {CLE_MODAL}')), \
                self.assertLogs('api.views', 'WARNING') as journal:
            resp = self.ocr()
        self.assertEqual(resp.status_code, 502)
        self.assertEqual(resp.json(), {'code': 'ai_bad_response', 'detail': lab_ai._ERRORS['bad_response'][1]})
        self.assertSansSecret(resp, '\n'.join(journal.output))


@override_settings(**REGLAGES_IA)
class AiStatusTests(SocleTestCase):
    """`GET /api/ai-status/` (vue commune `lab_ai.status_view`, I3 v7) : ce que le bandeau
    de l'atelier affiche avant tout appel d'IA. Même faux réseau que l'OCR."""

    def setUp(self):
        super().setUp()
        lab_ai._forget_service_token()
        self.addCleanup(lab_ai._forget_service_token)
        self.ia = FauxIA()
        p = mock.patch('api.lab_ai.requests.post', side_effect=lambda url, **kw: self.ia(url, **kw))
        p.start()
        self.addCleanup(p.stop)

    def etat(self, client=None):
        return (client or self.alice).get('/api/ai-status/')

    def test_prete_200_sans_cle_ni_appel_modal(self):
        tok = jeton('alice@exemple.org', sub='sub-alice')
        c = APIClient()
        c.credentials(HTTP_AUTHORIZATION=f'Bearer {tok}')
        resp = self.etat(c)
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(resp.json(), {'ready': True, 'code': None, 'state': None})
        self.assertEqual(resp['Cache-Control'], 'no-store')
        (_, url, kw), = self.ia.vers('hub')
        self.assertEqual((url, kw['headers']), (URL_CLE, {'Authorization': f'Bearer {tok}'}))
        self.assertEqual(self.ia.vers('modal'), [])
        for secret in SECRETS:
            self.assertNotIn(secret, resp.content.decode())

    def test_en_construction_200_etat_et_lien(self):
        self.ia = FauxIA(hub=[hub_409('not_ready', 'building')])
        resp = self.etat()
        self.assertEqual(resp.status_code, 200, resp.content)
        corps = resp.json()
        self.assertEqual((corps['ready'], corps['code'], corps['state'], corps['manage_url'],
                          corps['manage_label']),
                         (False, 'not_ready', 'building', MANAGE_URL, 'Suivre la construction'))
        self.assertIn('en cours de construction', corps['detail'])

    def test_budget_200_lien_vers_mes_cles(self):
        self.ia = FauxIA(hub=[hub_409('budget_reached')])
        corps = self.etat().json()
        self.assertEqual((corps['ready'], corps['code'], corps['state'], corps['manage_url'],
                          corps['manage_label']),
                         (False, 'budget', None, KEYS_URL, 'Voir ma consommation Modal'))

    def test_hub_en_panne_502_corps_uniforme(self):
        self.ia = FauxIA(hub=[Rep(500)])
        with self.assertLogs('api.lab_ai', 'WARNING'):
            resp = self.etat()
        self.assertEqual(resp.status_code, 502)
        self.assertEqual(resp.json(), {'code': 'ai_unavailable', 'detail': lab_ai._ERRORS['unavailable'][1]})
        self.assertEqual(resp['Cache-Control'], 'no-store')

    def test_sans_connexion_refuse_sans_appel(self):
        # Page publique (check-sso) : le frontend n'appelle pas sans session ; l'API refuse de toute façon.
        for client in (APIClient(),
                       self._avec(jeton('alice@exemple.org', azp='admin-cli')),
                       self._avec(jeton('alice@exemple.org', ['amis']))):
            with self.subTest():
                self.assertIn(self.etat(client).status_code, (401, 403))
        self.assertEqual(self.ia.appels, [])

    def test_post_refuse(self):
        self.assertEqual(self.alice.post('/api/ai-status/').status_code, 405)

    @staticmethod
    def _avec(tok):
        c = APIClient()
        c.credentials(HTTP_AUTHORIZATION=f'Bearer {tok}')
        return c


class MigrationPurgeTests(TransactionTestCase):
    """0008 vide le coffre, 0009 retire la table : aucune clé ne reste en base."""

    AVANT = [('api', '0007_dossier')]

    def _migrer(self, cible):
        executor = MigrationExecutor(connection)
        executor.loader.build_graph()
        executor.migrate(cible)

    def _dernieres(self):
        return MigrationExecutor(connection).loader.graph.leaf_nodes()

    def test_purge_puis_retrait(self):
        self.addCleanup(lambda: self._migrer(self._dernieres()))
        self._migrer(self.AVANT)
        with connection.cursor() as cur:
            cur.execute(
                'INSERT INTO ocr_key_vault (owner_email, mistral_key, updated_at)'
                ' VALUES (%s, %s, now()), (%s, %s, now())',
                ['alice@exemple.org', 'gAAAAA-cle-chiffree-alice', 'bob@exemple.org', 'cle-en-clair-bob'])

        self._migrer([('api', '0008_purger_cles_ocr')])
        with connection.cursor() as cur:
            cur.execute('SELECT count(*) FROM ocr_key_vault')
            self.assertEqual(cur.fetchone()[0], 0)

        self._migrer(self._dernieres())
        tables = connection.introspection.table_names()
        self.assertNotIn('ocr_key_vault', tables)
        # Aucune table de l'app ne garde une colonne de clé (tables de Django exclues).
        with connection.cursor() as cur:
            for table in [t for t in tables if not t.startswith(('django_', 'auth_'))]:
                noms = [c.name for c in connection.introspection.get_table_description(cur, table)]
                self.assertFalse([n for n in noms if 'key' in n.lower() or 'mistral' in n.lower()], table)
