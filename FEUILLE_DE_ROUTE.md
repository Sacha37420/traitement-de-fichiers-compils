# Feuille de route — traitement-de-fichiers-compils

Ce fichier est lu par une machine : `validate-app.sh` refuse de déployer s'il manque ou s'il ne
contient aucun lot au format ci-dessous, et `app-test.sh` lit la commande de test. Garder les titres
tels quels.

App livrée avant l'obligation de feuille de route : le Lot 1 résume l'existant. Les lots suivants
viennent de l'analyse du 2026-10-31 ; la vue d'ensemble est dans `to_do_global.md`, à la racine du
dépôt du lab. Légende : [C] constaté, [D] déduit.

**Pas de test de cloisonnement navigateur, à dessein** : la page est publique (`check-sso`) et
l'atelier tourne dans le navigateur. La protection tient dans l'API (groupe `developers`, propriétaire
et destinataires des partages), et ses tests backend la vérifient. La ligne suivante est l'exemption
déclarée que lit `validate-app.sh` (réservée aux apps du superutilisateur) :

cloisonnement : aucun — page publique en check-sso, protection dans l'API, tenue par ses tests backend

## Commande de test
python manage.py test

## Lot 1 — Existant : atelier dans le navigateur, dépôt et partage par email   ·   statut : livré
**Objectif :** traitements d'images, de PDF et de vidéo dans le navigateur, OCR par Mistral appelé
depuis le navigateur *(état d'alors ; OCR par le serveur au lot 4, puis par l'IA Modal de
l'utilisateur depuis le 2026-12-12)*. Le backend ne sert qu'au dépôt et au partage par email (octets dans `storage`,
compte de service).
**Tâches :**
- [x] Refonte « client-first » (lot 1 du projet) ; fichiers migrés vers `storage` (migration `0004`)
- [x] Huit correctifs du chantier tests : traversée de chemin, nom trop long, type MIME trop long, `kid`…
**Tests à passer avant de clore le lot :**
- [x] 57 tests backend
**Vérifié le :** 2026-10-31 — relevé par lecture (version en service = `18b8ab7`), tests non rejoués.

## Lot 2 — Contrôle des destinataires existants   ·   statut : livré
**Objectif :** aucun partage déjà en base n'est refusé par la nouvelle validation des adresses.
**Tâches :**
- [x] Jouer en lecture seule la requête SQL fournie dans `chantiers/tests/rapports/lora-fichiers.md` §(2) ; si elle rend des lignes, normaliser ces adresses
**Tests à passer avant de clore le lot :**
- [x] La requête rend 0 ligne
**Vérifié le :** 2026-11-01 — jouée dans une transaction `READ ONLY` sur `dev_sacha`, schéma `traitement_de_fichiers_compils` : 0 ligne, la table `partages` étant vide (0 partage en base). Expression contrôlée sur un écart provoqué : `a/b@c` et `a\b@c` refusées, `x@y.fr` acceptée. Rien à normaliser.

## Lot 3 — Recette en navigateur réel   ·   statut : livré
**Objectif :** prouver ce qui n'a jamais été vu en vrai navigateur : recadrage, filtres, rendu pdfjs,
aperçus vidéo, OCR, partage entre deux comptes.
**Tâches :**
- [x] Parcours scripté dans `lab-runner`, avec `e2e_member` et `e2edev` : déposer, partager, ouvrir chez le destinataire, retirer le partage
**Tests à passer avant de clore le lot :**
- [x] Le destinataire ouvre le fichier, puis reçoit 403 une fois le partage retiré
- [x] Recadrage, filtres et rendu PDF produisent un fichier téléchargeable
**Vérifié le :** 2026-12-20 — Chromium de `lab-runner`, `e2edev` (propriétaire) et `e2e_member` (destinataire),
API et `storage` réels, 15 contrôles verts : import d'une image et d'un PDF ; recadrage (600×400 → 327×217,
téléchargeable) ; « couleur → transparent » (73 % de pixels transparents) ; compression JPEG ; vignettes pdfjs
des 2 pages, suppression d'une page, PDF téléchargeable, conversion en une seule image ; enregistrement, partage à
`e2e_member`, qui télécharge le fichier (mêmes octets) et l'ouvre dans son atelier ; partage retiré ⇒ `403` de
`storage` et fichier absent de « Partagés avec moi » ; fichier supprimé. **Défaut trouvé et corrigé** : aucun PDF
ne s'ouvrait (« Impossible de lire ce PDF ») dans un navigateur sans `Uint8Array.prototype.toHex` (avant Chrome 140,
Safari 18.2, Firefox 133) — le build moderne de pdfjs 6 l'exige ; l'atelier charge désormais le build `legacy`
(`core/pdf.util.ts`, `angular.json`). Recette jouée sur ce build avant déploiement, rejouée après.

## Lot 4 — Gabarit front et documentation   ·   statut : livré
**Objectif :** même comportement que le gabarit corrigé (T3), et un README.
**Tâches :**
- [x] Polices en chemin relatif (`styles.scss:3-11`) ; `pkceMethod: 'S256'`
- [x] `tokenBases()` dans l'intercepteur : API de l'app et `…/storage-api/api/files` (lus directement par le navigateur) ; `storageUrl` ajouté à `env.js`
- [x] `check-sso` gardé tel quel (page publique) ; `login()` revient sur la page courante (`redirect-uri.ts` de lab-admin)
- [x] Clé Mistral hors du navigateur (chantier « failles », I3) : coffre par compte (`ocr_key_vault`, migration `0006`, `VAULT_ENCRYPTION_KEY`) ; `GET`/`PUT /api/ocr-key/` (`mistral_key_configured` seulement) ; OCR par `POST /api/ocr/` (20 Mo au plus, 413 avant lecture ; PDF, PNG, JPEG, WebP, GIF), le serveur appelle Mistral ; ancienne entrée `mistral_api_key` effacée de `localStorage`. L'OCR demande désormais d'être connecté ; les autres opérations restent anonymes.
  **Remplacé le 2026-12-12 (chantier modal-ia)** : `POST /api/ocr/` appelle l'IA Modal de l'utilisateur (`api/lab_ai.py`, `deepseek-ocr`) ; coffre et route `ocr-key/` retirés (migrations `0008_purger_cles_ocr`, `0009_retirer_coffre_ocr`)
- [x] Ports liés à `${LAB_BIND_ADDR:-127.0.0.1}`
- [x] `README.md` : but, traitements, OCR (par le serveur, coffre chiffré), partage, tests *(coffre remplacé le 2026-12-12, modal-ia : README réécrit pour l'IA Modal, lots 7 et 8)*
**Tests à passer avant de clore le lot :**
- [x] `python manage.py test api.tests.test_coffre` passait (test retiré avec le coffre le 2026-12-12 ; configured seul, chiffré en base, clé d'autrui ni lue ni utilisée, autre `azp` refusé, Mistral simulé recevant la clé du coffre, 413, 502/504)
- [x] Interception Playwright : aucun en-tête `Authorization` vers une autre origine que l'API — vérifié le 2026-11-01 (lab-runner, `e2e_member`)
- [x] WOFF2 en 200 — vérifié le 2026-11-01 (lab-runner, `e2e_member`)
**Vérifié le :** 2026-11-01 — `bash chantiers/tests/essai.sh traitement-de-fichiers-compils` : 73 tests, OK ; `npx ng build` sans erreur — non déployé ; vérifications navigateur à faire après déploiement.
Statut passé à « livré » le 2026-11-08 (relecture de nuit) : toutes les tâches et tous les tests cochés (navigateur le 2026-11-01, commit `6e12c17`), mis en service le 2026-11-01 (section « Mise en service » ; `scripts/app-status.sh` : déploiement `3feb3bc`, backend `ok`). README relu contre `backend/api/urls.py` et `config/settings.py:156,163` : juste.

## Lot 5 — Évolutions possibles   ·   statut : à faire
**Objectif :** pistes notées pendant la refonte, à confirmer par l'usage (Ⓟ).
**Tâches :**
- [ ] Partage à un groupe LDAP
- [ ] « Tout télécharger » en zip
- [ ] Aperçu HTML/SVG (jamais rendu dans la page : passer par un bac à sable)
**Tests à passer avant de clore le lot :**
- [ ] À définir avec chaque tâche retenue
**Vérifié le :**

## Lot 6 — Dossiers et hiérarchie storage   ·   statut : en cours
**Objectif :** chantier « storage-hierarchie » (contrat v2, `chantiers/storage-hierarchie/` du lab) :
plus de centaines de partages `tdfc-…` à la racine de storage. Tout partage de l'app est rangé sous
le conteneur `traitement-de-fichiers-compils` (au compte de service) ; les images extraites d'une
vidéo vont dans un **Dossier** (un seul partage `tdfc-d-<hex>`, noms lisibles) ; un fichier isolé
ou partagé garde un partage à lui (partager un fichier n'ouvre jamais les autres).
**Tâches :**
- [x] Modèle `Dossier` (table `dossiers`), `Fichier.dossier` (PROTECT), migration `0007` sans appel réseau
- [x] `storage_client.create_share` : création explicite avant l'upload, rattachée au conteneur ou au partage du dossier ; jamais un dépôt en échec à cause du rattachement (racine + avertissement)
- [x] API : `GET`/`POST /api/dossiers/`, `DELETE /api/dossiers/<id>/` (partages enfants d'abord) ; `dossier` à l'envoi (le mien seulement) ; `?dossier=<id>|aucun` ; partager un fichier d'un dossier le sort dans un partage enfant du dossier
- [x] Commande `python manage.py rattacher_partages_storage [--check]` (regroupe `<base>-frame-<N>`, déplace les octets, rattache), rejouable après interruption
- [x] Frontend : extraction d'images marquée d'un groupe (nom de la vidéo) → un dossier par groupe et par session à l'envoi ; « Mes fichiers » : colonne et filtre Dossier, suppression d'un dossier
- [ ] Après déploiement (architecte) : transfert du conteneur au compte de service (I0), `--check`, puis la commande
**Tests à passer avant de clore le lot :**
- [x] `python manage.py test` : 101 tests (dont `test_dossiers`, `test_rattacher` : dossier d'autrui refusé, destinataire jamais membre du dossier, reprise après interruption sans perte ni doublon, taille vérifiée)
- [x] `npx ng build` (production) sans erreur
- [ ] `rattacher_partages_storage --check` conclut « Rien à faire » sur les données réelles après la commande
**Vérifié le :** 2026-11-15 — `chantiers/tests/essai.sh` (clone `host/storage-hierarchie`) : 101 tests OK ; `makemigrations --check` : rien ; `ng build` OK. Non déployé, commande non jouée sur les données réelles.

## Lot 7 — IA par Modal (modal-ia)   ·   statut : livré
**Objectif :** l'OCR passe par l'IA du lab — Modal, avec le compte Modal de l'utilisateur, clé remise
par oauth-hub à chaque appel ; plus aucune clé de fournisseur gardée par l'app (contrat
`chantiers/modal-ia/` du lab, v6).
**Tâches :**
- [x] `POST /api/ocr/` → `lab_ai.ocr(..., user_token=request.auth)` ; PDF, PNG, JPEG (400 sinon), 20 Mo (413), avant tout appel ; erreurs uniformes `ai_<code>`, jamais 500
- [x] Coffre `OcrKeyVault` et route `ocr-key/` retirés ; clés effacées (`0008_purger_cles_ocr`, puis `0009_retirer_coffre_ocr`)
- [x] `backend/lab-ai.json` (service `ocr`, `deepseek-ocr`) ; `enregistrer_ia` au démarrage (`CMD` forme v5)
**Tests à passer avant de clore le lot :**
- [x] `python manage.py test` : 151 tests (dont `test_ocr_ia`, `test_lab_ai`, purge par migration)
- [x] `npx ng build` sans erreur
**Vérifié le :** 2026-12-12 — PR #3 et #4 ; mis en service le 2026-12-12 (déploiement `94743ac`, tests backend `ok`). Non éprouvé : un vrai appel OCR sur Modal.

## Lot 8 — Lisibilité de l'IA (modal-ia v7)   ·   statut : en cours
**Objectif :** l'utilisateur voit l'état de l'IA avant l'échec, et chaque erreur dit la vraie cause avec
le bon lien (contrat modal-ia v7.1, § 9).
**Tâches :**
- [x] Copies à l'identique du gabarit : `api/lab_ai.py` (I3 v7), `enregistrer_ia.py`, `api/tests/test_lab_ai*.py`, `test_enregistrer_ia.py`, `frontend/src/app/shared/lab-ai/`
- [x] `GET /api/ai-status/` (`lab_ai.status_view`) ; erreurs par `LabAIError.as_dict()` (`state`, `manage_label`) — `api/ai_errors.py` retiré
- [x] Atelier : bandeau `<app-ai-status-banner />` en tête (seulement connecté : page publique en `check-sso`) ; erreurs d'OCR par `<app-ai-error>` ; plus aucun libellé de lien écrit en dur ; fenêtre de connexion sans promesse d'IA « activée »
- [x] `lab-ai.json` : `"title": "Atelier de fichiers"` ; `LAB_AI_WAIT_S`/`LAB_AI_TIMEOUT_S` à 55 + 55 ; `VAULT_ENCRYPTION_KEY` facultative (plus rien ne la lit)
- [ ] Déploiement par l'architecte, **après** celui d'oauth-hub v7 (un `title` est refusé par un oauth-hub v6)
**Tests à passer avant de clore le lot :**
- [x] `python manage.py test` : 174 tests (identité sha256, `ai-status` prête / en construction / budget / panne / sans connexion, 409 `building` et budget de l'OCR avec `state` et `manage_label`)
- [x] `npx ng build` sans erreur ; `lab-ai.spec.ts` sous Node : 9/9
- [ ] En navigateur réel après déploiement : bandeau absent hors connexion, présent et juste une fois connecté sans IA activée
**Vérifié le :** 2026-12-12 — `chantiers/tests/essai.sh` (clone `host/modal-ia-v7-C2-tdfc`) : 174 tests OK ; `ng build` OK (conteneur jetable). Non déployé.

## Mise en service — chantier « failles » (2026-11-01)
Les mentions « non déployé » ci-dessus datent d'avant cette mise en service. Image construite pendant
que l'ancienne tournait, `scripts/app-test.sh` : 73 tests OK, puis `up -d --no-build` ; ports
publiés sur `127.0.0.1` ; client Keycloak passé en PKCE S256 exigé, URI de retour réduites à celles de
l'app (`create-app-client.sh --pkce --prune-uris`) ; cloisonnement : aucun test navigateur à dessein (protection dans l'API).
Restent les vérifications en navigateur réel notées dans les lots (images, coffres de clés, envois).
*(Coffre de clés remplacé le 2026-12-12, modal-ia : voir lots 7 et 8.)*
