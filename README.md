# Traitement de fichiers compilés

Atelier de fichiers du lab : importer des images, des PDF et des vidéos, les
transformer, puis les télécharger ou les garder sur le serveur et les partager.

## Ce qui se passe où

- **Traitements dans le navigateur.** Recadrage, conversion, pages d'un PDF,
  fusion, images d'une vidéo, vectorisation… : tout est fait dans la page, sans
  envoyer le fichier. L'atelier est utilisable **sans connexion** pour ces
  opérations.
- **OCR par le serveur, par l'IA du lab.** L'opération « OCR → HTML » demande
  d'être connecté. Le navigateur envoie le document à l'API de l'app
  (`POST /api/ocr/`), qui le passe à l'IA du lab (`backend/api/lab_ai.py` :
  Modal, **avec le compte Modal de l'utilisateur**, clé remise par oauth-hub à
  chaque appel), et la page met le résultat en forme (HTML autonome).
  - Aucune clé n'est saisie ni gardée par l'app. L'utilisateur active l'IA de
    l'app pour lui-même dans oauth-hub (« Mes IA ») après y avoir déposé son jeton
    Modal (« Mes clés »).
  - **État visible avant l'échec** : une fois connecté, un bandeau en tête de
    l'atelier (`<app-ai-status-banner />`, `frontend/src/app/shared/lab-ai/`) lit
    `GET /api/ai-status/` et dit si l'IA n'est pas activée, en construction, en échec,
    à mettre à jour ou à court de crédit, avec le lien utile. Sans connexion (page
    publique en `check-sso`), rien n'est demandé.
  - **Erreur d'un appel** : corps uniforme `{"code": "ai_<code>", "detail",
    "manage_url"?, "manage_label"?, "state"?}` (`LabAIError.as_dict()`), par exemple
    `409 ai_not_ready` ; la page l'affiche par `<app-ai-error>` — phrase **et texte
    du lien** viennent du serveur, aucun libellé n'est écrit dans le frontend.
  - `api/lab_ai.py`, `api/management/commands/enregistrer_ia.py` et
    `frontend/src/app/shared/lab-ai/` sont des **copies à l'identique** du gabarit du
    lab (sha256 vérifiés par `api/tests/test_lab_ai_identite.py`) : ne pas les
    modifier ici.
  - Service déclaré dans `backend/lab-ai.json` (un service `ocr`, titre « Atelier
    de fichiers » affiché par oauth-hub), envoyé à oauth-hub au démarrage
    (`python manage.py enregistrer_ia`).
  - Délais : `LAB_AI_WAIT_S` et `LAB_AI_TIMEOUT_S`, 55 s chacun par défaut (sous
    le délai de 120 s de gunicorn).
  - Historique : jusqu'au 2026-12-12, l'OCR appelait Mistral avec une clé gardée
    dans un coffre chiffré de l'app (`VAULT_ENCRYPTION_KEY`) — remplacé le
    2026-12-12 (chantier modal-ia) ; coffre et clés effacés.
  - Limite : 20 Mo par document (`OCR_MAX_OCTETS`, 413 avant tout appel).
    Types : PDF, PNG, JPEG (400 avant tout appel pour les autres).
- **Fichiers gardés sur le serveur.** Les octets vivent dans le service
  `storage` du lab ; cette app ne garde que les métadonnées et les droits.
- **Partage par email.** Le propriétaire d'un fichier le partage avec une
  adresse ; le destinataire le voit dans « Partagés avec moi » et peut le lire.
  Seul le propriétaire supprime ou retire un partage.

L'API est réservée aux membres du groupe requis de l'app (contrôle du client
émetteur du jeton et des groupes dans `backend/api/authentication.py`).

## Tests

```bash
cd backend
python manage.py test
```

Les tests n'appellent ni Keycloak, ni `storage`, ni oauth-hub, ni Modal : le
réseau est simulé (`backend/api/tests/socle.py`, `backend/api/tests/test_ocr_ia.py`).
