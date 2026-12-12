import os
from decouple import config

SECRET_KEY = config('SECRET_KEY', default='django-insecure-traitement-de-fichiers-compils')
DEBUG = config('DEBUG', default=False, cast=bool)
ALLOWED_HOSTS = config('ALLOWED_HOSTS', default='*').split(',')

SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
USE_X_FORWARDED_HOST = True
FORCE_SCRIPT_NAME = config('SCRIPT_NAME', default='')

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

INSTALLED_APPS = [
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'rest_framework',
    'corsheaders',
    'drf_spectacular_sidecar',
    'drf_spectacular',
    'api',
]

MIDDLEWARE = [
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.common.CommonMiddleware',
]

ROOT_URLCONF = 'config.urls'
WSGI_APPLICATION = 'config.wsgi.application'

_DB_SCHEMA = config('DB_SCHEMA', default='traitement_de_fichiers_compils')

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'HOST':     config('DB_HOST',     default='postgres'),
        'PORT':     config('DB_PORT',     default=5432, cast=int),
        'NAME':     config('DB_NAME',     default='devdb'),
        'USER':     config('DB_USER',     default='devuser'),
        'PASSWORD': config('DB_PASSWORD', default='devpassword'),
        'OPTIONS': {
            'options': f'-c search_path={_DB_SCHEMA},public',
        },
    }
}

DB_SCHEMA = _DB_SCHEMA
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
USE_TZ = True

REST_FRAMEWORK = {
    'DEFAULT_SCHEMA_CLASS': 'drf_spectacular.openapi.AutoSchema',
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'api.authentication.KeycloakJWTAuthentication',
    ],
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.IsAuthenticated',
    ],
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 10,
}

KEYCLOAK_ISSUER_URI = config('KEYCLOAK_ISSUER_URI', default='http://keycloak:8080/realms/ssolab')
KEYCLOAK_CLIENT_ID = config('KEYCLOAK_CLIENT_ID', default='swagger-ui')
# Groupes autorisés à utiliser l'API, séparés par des virgules. Vide ⇒ toute
# personne authentifiée sur ce client passe. Renseigné par create-app-client.sh
# à partir de --require-group.
KEYCLOAK_REQUIRED_GROUPS = config('KEYCLOAK_REQUIRED_GROUPS', default='')
KEYCLOAK_PUBLIC_URL = config('KEYCLOAK_PUBLIC_URL', default=None)
KEYCLOAK_REALM = config('KEYCLOAK_REALM', default=None)

if KEYCLOAK_PUBLIC_URL and KEYCLOAK_REALM:
    _KEYCLOAK_ISSUER_FOR_UI = f"{KEYCLOAK_PUBLIC_URL.rstrip('/')}/realms/{KEYCLOAK_REALM}"
else:
    _KEYCLOAK_ISSUER_FOR_UI = KEYCLOAK_ISSUER_URI

SPECTACULAR_SETTINGS = {
    'TITLE': 'Traitement de Fichiers Compilés API',
    'DESCRIPTION': 'Documentation interactive OpenAPI/Swagger',
    'VERSION': '1.0.0',
    'SERVE_INCLUDE_SCHEMA': False,
    'SECURITY': [{'BearerAuth': []}],
    'COMPONENTS': {
        'securitySchemes': {
            'BearerAuth': {
                'type': 'oauth2',
                'flows': {
                    'authorizationCode': {
                        'authorizationUrl': f'{_KEYCLOAK_ISSUER_FOR_UI}/protocol/openid-connect/auth',
                        'tokenUrl': f'{_KEYCLOAK_ISSUER_FOR_UI}/protocol/openid-connect/token',
                        'scopes': {
                            'openid': 'OpenID Connect scope',
                            'profile': 'Profile scope',
                            'email': 'Email scope',
                        },
                    }
                }
            }
        }
    },
    'SWAGGER_UI_DIST': f'{FORCE_SCRIPT_NAME}/api/docs/sidecar',
    'SWAGGER_UI_FAVICON_HREF': f'{FORCE_SCRIPT_NAME}/api/docs/sidecar/favicon-32x32.png',
    'SWAGGER_UI_OAUTH2_CONFIG': {
        'clientId': KEYCLOAK_CLIENT_ID,
        'usePkceWithAuthorizationCodeGrant': True,
        'scope': 'openid profile email',
        'authorizationUrl': f'{_KEYCLOAK_ISSUER_FOR_UI}/protocol/openid-connect/auth',
        'tokenUrl': f'{_KEYCLOAK_ISSUER_FOR_UI}/protocol/openid-connect/token',
        'oauth2RedirectUrl': f'{FORCE_SCRIPT_NAME}/api/docs/oauth2-redirect.html',
    },
    'POSTPROCESSING_HOOKS': [
        'config.spectacular_hooks.add_bearer_security',
    ],
}

CORS_ALLOW_ALL_ORIGINS = DEBUG

if not DEBUG:
    _cors_explicit = config('CORS_ALLOWED_ORIGINS', default='')
    _cors_list = [s for s in _cors_explicit.split(',') if s]
    if not _cors_list:
        _fport = config('PORT_FRONTEND', default='')
        _wan = config('SERVER_URL_WAN', default='')
        _lan = config('SERVER_URL_LAN', default='')
        _local = config('FRONTEND_URL', default='')
        for _o in [_local,
                   f"{_wan}:{_fport}" if _wan and _fport else '',
                   f"{_lan}:{_fport}" if _lan and _fport else '']:
            if _o and _o not in _cors_list:
                _cors_list.append(_o)
    CORS_ALLOWED_ORIGINS = _cors_list
else:
    CORS_ALLOWED_ORIGINS = []

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [os.path.join(BASE_DIR, 'templates')],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

DATA_UPLOAD_MAX_MEMORY_SIZE = 104857600  # 100 MB
FILE_UPLOAD_MAX_MEMORY_SIZE = 104857600

# Limite de poids par fichier envoyé au backend (défaut : 25 Mo).
MAX_FICHIER_OCTETS = config('MAX_FICHIER_OCTETS', default=26214400, cast=int)

# ── Coffre des clés d'API (contrat « failles », I3) ───────────────────────────
# Clé Fernet du coffre (api/fields.py), SANS valeur par défaut : jamais dérivée
# de SECRET_KEY — faire tourner SECRET_KEY ne doit ni détruire ni livrer les clés.
# Plus aucun champ chiffré depuis le retrait du coffre OCR (modal-ia, migrations
# 0008-0009) : plus rien ne la lit en service. api/fields.py reste importé par la
# migration 0006 (définition du champ) ; 0008 supprime sans lire ni déchiffrer. D'où
# un défaut vide (modal-ia v7) : une installation neuve n'a plus à la fournir.
VAULT_ENCRYPTION_KEY = config('VAULT_ENCRYPTION_KEY', default='')
# Poids maximal d'un document envoyé à l'OCR (POST /api/ocr/), 20 Mo par défaut :
# c'est aussi la limite de l'OCR du lab (Modal répond 413 au-delà).
OCR_MAX_OCTETS = config('OCR_MAX_OCTETS', default=20971520, cast=int)

# ── Stockage des fichiers (délégué à l'app storage) ───────────────────────────
# Les octets ne sont plus dans devdb (ancien Fichier.fichier_binaire, un
# BinaryField — voir CLAUDE.md racine, section « Fichiers rasters / médias ») :
# ils vivent dans un unique partage de l'app storage, écrit et lu par le compte
# de service 'traitement-de-fichiers-compils-admin'. Le cloisonnement entre
# utilisateurs reste porté par api/views.py (_owned / _accessible) — storage ne
# connaît ni Fichier.proprietaire ni Partage. Cf. api/storage_client.py.
STORAGE_INTERNAL_URL = config('STORAGE_INTERNAL_URL', default='http://storage-backend:8000')
# Ancien partage global unique — plus utilisé pour l'upload (voir
# STORAGE_NAMESPACE_PREFIX ci-dessous, un Share par Fichier désormais), gardé
# pour la marche arrière de la migration 0004_fichier_storage uniquement.
STORAGE_NAMESPACE = config('STORAGE_NAMESPACE', default='traitement-de-fichiers-compils')
# Préfixe des Share storage créés un par Fichier (cf. api/storage_client.py
# pour le choix de cette abréviation plutôt que le nom complet de l'app, et
# api/views.py pour la création). Doit correspondre au write_prefix du compte
# de service côté storage (KEYCLOAK_SERVICE_WRITE_PREFIXES=
# traitement-de-fichiers-compils-admin:tdfc-, storage/.env).
STORAGE_NAMESPACE_PREFIX = config('STORAGE_NAMESPACE_PREFIX', default='tdfc-')
# URL PUBLIQUE (côté navigateur) de l'API storage, pour l'accès direct
# frontend → storage (FichierSerializer.get_fichier_url) — distincte de
# STORAGE_INTERNAL_URL (résolution DNS interne au réseau Docker, inatteignable
# depuis le navigateur de l'utilisateur). Même origine que cette app derrière
# Caddy (chemin /storage-api, cf. storage/docker-compose.yml) ⇒ pas de CORS à
# gérer en déploiement normal (DOMAIN renseigné). Sans DOMAIN (dev local sans
# Caddy), retombe sur le port propre du backend storage (8093, cf.
# dev/CLAUDE.md tableau des sous-modules) — CORS doit alors autoriser cette
# origine côté storage, hors du périmètre de cette app.
DOMAIN = config('DOMAIN', default='CHANGE_ME')
if DOMAIN and DOMAIN != 'CHANGE_ME':
    STORAGE_PUBLIC_BASE_URL = f'https://{DOMAIN}/storage-api'
else:
    STORAGE_PUBLIC_BASE_URL = config('STORAGE_PUBLIC_BASE_URL', default='http://localhost:8093')
# Compte de service (client_credentials) — client compagnon confidentiel créé
# par create-app-client.sh, déclenché par la présence de
# .keycloak-service-account-roles (fichier sans aucun rôle : cette app
# n'administre pas Keycloak, elle n'utilise ce client que pour storage).
KEYCLOAK_ADMIN_CLIENT_ID = config(
    'KEYCLOAK_ADMIN_CLIENT_ID', default='traitement-de-fichiers-compils-admin',
)
KEYCLOAK_ADMIN_CLIENT_SECRET = config('KEYCLOAK_ADMIN_CLIENT_SECRET', default='')

# ── IA du lab (Modal, par oauth-hub) — api/lab_ai.py, contrat modal-ia I3 ──────
LAB_AI_APP = config('LAB_AI_APP', default=KEYCLOAK_CLIENT_ID)
LAB_AI_OAUTH_HUB_URL = config('LAB_AI_OAUTH_HUB_URL', default='http://oauth-hub-backend:8000')
# Compte de service <app>-admin : par défaut celui que create-app-client.sh écrit déjà
# (KEYCLOAK_ADMIN_CLIENT_ID/SECRET) — jamais un second exemplaire du secret.
LAB_AI_SERVICE_CLIENT_ID = config('LAB_AI_SERVICE_CLIENT_ID', default=config('KEYCLOAK_ADMIN_CLIENT_ID', default=''))
LAB_AI_SERVICE_CLIENT_SECRET = config('LAB_AI_SERVICE_CLIENT_SECRET', default=config('KEYCLOAK_ADMIN_CLIENT_SECRET', default=''))
LAB_AI_KEYCLOAK_TOKEN_URL = config('LAB_AI_KEYCLOAK_TOKEN_URL', default='http://keycloak:8080/realms/ssolab/protocol/openid-connect/token')
# 55 + 55 : sous le `timeout = 120` de gunicorn (contrat modal-ia, I3 v7).
LAB_AI_WAIT_S = config('LAB_AI_WAIT_S', default=55, cast=int)
LAB_AI_TIMEOUT_S = config('LAB_AI_TIMEOUT_S', default=55, cast=int)
