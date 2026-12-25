import os
from pathlib import Path

from .admin_theme import UNFOLD

BASE_DIR = Path(__file__).resolve().parent.parent
DEBUG = os.environ.get("DJANGO_DEBUG", "1") == "1"
SECRET_KEY = (
    os.environ.get("DJANGO_SECRET_KEY", "django-insecure-pyoautor-local-development")
    if DEBUG else os.environ["DJANGO_SECRET_KEY"]
)
ALLOWED_HOSTS = os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
DEV_CSRF_ORIGINS = (
    "http://localhost:5173,http://127.0.0.1:5173,"
    "http://localhost:4173,http://127.0.0.1:4173"
)
CSRF_TRUSTED_ORIGINS = [
    origin for origin in os.environ.get(
        "DJANGO_CSRF_TRUSTED_ORIGINS", DEV_CSRF_ORIGINS if DEBUG else ""
    ).split(",") if origin
]
ROOT_URLCONF = "pyoautor.urls"
LOGIN_REDIRECT_URL = "/admin/"
INSTALLED_APPS = [
    "unfold",
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "courses",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request",
        "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages",
    ]},
}]
DATABASES = {"default": {
    "ENGINE": "django.db.backends.postgresql",
    "NAME": os.environ.get("POSTGRES_DB", "pyoautor"),
    "USER": os.environ.get("POSTGRES_USER", "pyoautor"),
    "PASSWORD": os.environ.get("POSTGRES_PASSWORD", "pyoautor-dev") if DEBUG else os.environ["POSTGRES_PASSWORD"],
    "HOST": os.environ.get("POSTGRES_HOST", "127.0.0.1"),
    "PORT": os.environ.get("POSTGRES_PORT", "5432"),
}}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
STATIC_URL = "/static/" if DEBUG else "/assets/static/"
STATIC_ROOT = Path(os.environ.get("PYOAUTOR_STATIC_ROOT", BASE_DIR / "staticfiles"))
LANGUAGE_CODE = "fa"
TIME_ZONE = "Asia/Tehran"
USE_TZ = True
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG
if os.environ.get("TOAPI_KEY"):
    PYOAUTOR_AI_KEY = os.environ["TOAPI_KEY"]
    PYOAUTOR_AI_MODEL = os.environ.get("TOAPI_MODEL", "gpt-4.1-mini-official")
    PYOAUTOR_AI_BASE_URL = "https://api.toapis.com/v1"
else:
    PYOAUTOR_AI_KEY = os.environ.get("OPENAI_API_KEY", "")
    PYOAUTOR_AI_MODEL = os.environ.get("PYOAUTOR_AI_MODEL", "")
    PYOAUTOR_AI_BASE_URL = os.environ.get("PYOAUTOR_AI_BASE_URL", "https://api.openai.com/v1")
PYOAUTOR_TTS_MODEL = os.environ.get("PYOAUTOR_TTS_MODEL", "")
PYOAUTOR_CANVAS = {
    name: os.environ.get("PYOAUTOR_CANVAS_" + name.upper(), "")
    for name in ("issuer", "authorization", "jwks", "launch", "client_id", "deployment", "course", "lesson")
}
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["rest_framework.authentication.SessionAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
}
