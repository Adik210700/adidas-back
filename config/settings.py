from pathlib import Path
import os
from dotenv import load_dotenv
from datetime import timedelta


"""ENV UTILS"""
def _split_csv(val: str) -> list[str]:
    return [x.strip() for x in val.split(",") if x and x.strip()]

def _parse_origins(raw: str) -> list[str]:
    if not raw:
        return []
    out = []
    for item in _split_csv(raw):
        v = item.rstrip("/")
        if v.startswith(("http://", "https://")):
            out.append(v)
        else:
            # если пришло просто "localhost:5173" или "localhost" — добавим http
            out.append(f"http://{v}")
    return out


""""BASE SETTINGS"""
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

SECRET_KEY = os.getenv('SECRET_KEY')
DEBUG = os.getenv("DEBUG", "1") == "1"

FRONTEND_URL = os.getenv("FRONTEND_URL")


INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',

    # our apps
    'doc_types',
    'property',
    'user.apps.AuthConfig',

    # API
    'rest_framework',
    'drf_spectacular',
    'drf_spectacular_sidecar',
    'corsheaders',
    'simple_history'
]

AUTH_USER_MODEL = "user.User"

MIDDLEWARE = [
    'corsheaders.middleware.CorsMiddleware',

    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'simple_history.middleware.HistoryRequestMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]



ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]



WSGI_APPLICATION = 'config.wsgi.application'



DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.getenv("POSTGRES_DB"),
        "USER": os.getenv("POSTGRES_USER"),
        "PASSWORD": os.getenv("POSTGRES_PASSWORD"),
        "HOST": os.getenv("POSTGRES_HOST"),
        "PORT": os.getenv("POSTGRES_PORT"),
    }
}



AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]


"""ADDED SETTINGS"""
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework_simplejwt.authentication.JWTAuthentication",
        "rest_framework.authentication.SessionAuthentication",  # чтобы админка работала
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
}


SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(
        minutes=int(os.getenv("JWT_ACCESS_MINUTES", "60"))
    ),
    "REFRESH_TOKEN_LIFETIME": timedelta(
        days=int(os.getenv("JWT_REFRESH_DAYS", "30"))
    ),
    "ROTATE_REFRESH_TOKENS": os.getenv("JWT_ROTATE_REFRESH", "0") == "1",
    "BLACKLIST_AFTER_ROTATION": True,  # потребует 'rest_framework_simplejwt.token_blacklist' в INSTALLED_APPS
    "AUTH_HEADER_TYPES": ("Bearer",),
    # остальные опции по необходимости...
}


CORS_ALLOWED_ORIGINS = _parse_origins(os.getenv("CORS_ALLOWED_ORIGINS", ""))
CSRF_TRUSTED_ORIGINS =  _parse_origins(os.getenv("CORS_ALLOWED_ORIGINS", ""))
CORS_EXPOSE_HEADERS = ["Content-Disposition"]  # чтобы имя файла было видно в браузере при скачивании

# Чтобы токены активации были одноразовыми и сгорающими
PASSWORD_RESET_TIMEOUT = 60 * 60 * 24  # 24 часа


# EMAILS
CORPORATE_EMAIL_DOMAIN=os.getenv("CORPORATE_EMAIL_DOMAIN")
if not CORPORATE_EMAIL_DOMAIN:
    raise ValueError("CORPORATE_EMAIL_DOMAIN не задан в .env")

EMAIL_HOST = 'smtp.gmail.com'
EMAIL_PORT = '587'
EMAIL_USE_TLS = True
EMAIL_HOST_USER = os.environ.get('EMAIL_HOST_USER')
EMAIL_HOST_PASSWORD = os.environ.get('EMAIL_HOST_PASSWORD')
DEFAULT_FROM_EMAIL = EMAIL_HOST_USER


SPECTACULAR_SETTINGS = {
    "TITLE": "Petroleum API",
    "DESCRIPTION": "API для недвижимости, документов и типовых операций",
    "VERSION": "1.0.0",
    "SERVE_PERMISSIONS": ["rest_framework.permissions.AllowAny"],
    # JWT кнопка Authorize
    "SECURITY": [{"BearerAuth": []}],
    "COMPONENT_SPLIT_REQUEST": True,
}




LANGUAGE_CODE = 'ru'

TIME_ZONE = 'UTC'

USE_I18N = True

USE_TZ = True


STATIC_URL = 'static/'
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"


DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'