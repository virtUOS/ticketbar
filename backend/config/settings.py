# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Django settings for ticketBAR (Anmeldung zu Veranstaltungen)."""
import os
from pathlib import Path

from corsheaders.defaults import default_headers
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent


def _env_list(name, default):
    """Comma-separated env var → list, dropping blanks.

    An empty or trailing-comma value (e.g. CORS_ALLOWED_ORIGINS unset in
    docker-compose) yields [] rather than [''], which would otherwise fail
    Django's system checks (e.g. corsheaders.E013).
    """
    return [item.strip() for item in os.environ.get(name, default).split(",") if item.strip()]


def _int_or_default(name, default):
    """Env var → int; a blank or malformed value falls back to the default
    (so a typo in the AI config can't crash Django at startup)."""
    try:
        return int(os.environ.get(name, ""))
    except (TypeError, ValueError):
        return default


SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "dev-insecure-secret-key-change-me")

DEBUG = os.environ.get("DJANGO_DEBUG", "1") == "1"

# Refuse to start a production instance on the development key — a forgotten
# .env variable would otherwise sign sessions and CSRF tokens with a public value.
if not DEBUG and SECRET_KEY.startswith("dev-insecure"):
    raise ImproperlyConfigured(
        "DJANGO_SECRET_KEY must be set to a long random value when DJANGO_DEBUG=0."
    )

ALLOWED_HOSTS = _env_list(
    "DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,0.0.0.0,backend"
)

INSTALLED_APPS = [
    "modeltranslation",
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.postgres",
    # Third-party
    "rest_framework",
    "corsheaders",
    "mozilla_django_oidc",
    "basicbar_auth",
    "basicbar_integrations",
    # Local apps
    "common",
    "accounts",
    "organizers",
    "venues",
    "events",
    "registrations",
    "mailing",
    "program",
    "manage",
    "participants",
]

AUTH_USER_MODEL = "accounts.User"

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "django.template.context_processors.i18n",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ.get("POSTGRES_DB", "ticketbar"),
        "USER": os.environ.get("POSTGRES_USER", "ticketbar"),
        "PASSWORD": os.environ.get("POSTGRES_PASSWORD", "ticketbar"),
        "HOST": os.environ.get("POSTGRES_HOST", "localhost"),
        "PORT": os.environ.get("POSTGRES_PORT", "5432"),
        # Native psycopg connection pool (Django 5.1): caps concurrent
        # PostgreSQL connections under ASGI; request threads briefly wait
        # instead of failing.
        "OPTIONS": {
            "pool": {"min_size": 2, "max_size": 20, "timeout": 10},
        },
    }
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en"
TIME_ZONE = "Europe/Berlin"
USE_I18N = True
USE_TZ = True

LANGUAGES = [("en", "English"), ("de", "German")]
LOCALE_PATHS = [BASE_DIR / "locale"]

# Authored-content i18n (django-modeltranslation, basicbar-Konvention):
# per-language columns for authoring fields, distinct from the UI i18n above.
MODELTRANSLATION_LANGUAGES = tuple(code for code, _ in LANGUAGES)
MODELTRANSLATION_DEFAULT_LANGUAGE = os.environ.get("CONTENT_DEFAULT_LANGUAGE", "de")
if MODELTRANSLATION_DEFAULT_LANGUAGE not in MODELTRANSLATION_LANGUAGES:
    raise ValueError(
        f"CONTENT_DEFAULT_LANGUAGE={MODELTRANSLATION_DEFAULT_LANGUAGE!r} is not one "
        f"of the supported languages {MODELTRANSLATION_LANGUAGES}."
    )
MODELTRANSLATION_FALLBACK_LANGUAGES = (
    MODELTRANSLATION_DEFAULT_LANGUAGE,
    *(c for c in MODELTRANSLATION_LANGUAGES if c != MODELTRANSLATION_DEFAULT_LANGUAGE),
)

STATIC_URL = "static/"
# Target for `collectstatic` in production (served by the reverse proxy).
STATIC_ROOT = BASE_DIR / "staticfiles"

# Uploaded media.
MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

# App-specific cookie names: browsers share cookies per host regardless of
# port, so other tools on the same host (e.g. several -bar tools on localhost
# in development) would overwrite "sessionid"/"csrftoken" and log each other out.
SESSION_COOKIE_NAME = "ticketbar_sessionid"
CSRF_COOKIE_NAME = "ticketbar_csrftoken"

# Behind a TLS-terminating reverse proxy in production: trust its forwarded
# host/scheme so absolute URLs use https, and require secure cookies.
if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    USE_X_FORWARDED_HOST = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Allow the React/Vite dev server to call the API during development.
CORS_ALLOWED_ORIGINS = _env_list(
    "CORS_ALLOWED_ORIGINS",
    "http://localhost:5181,http://127.0.0.1:5181",
)
# The SPA calls the API with the session cookie (same-site localhost).
CORS_ALLOW_CREDENTIALS = True
# The public form sends its university-login proof as a header, never as a cookie.
CORS_ALLOW_HEADERS = (*default_headers, "x-ticketbar-proof")
# Cross-origin POSTs from the SPA carry the CSRF token; trust its origin.
CSRF_TRUSTED_ORIGINS = _env_list(
    "CSRF_TRUSTED_ORIGINS",
    "http://localhost:5181,http://localhost:8009",
)

REST_FRAMEWORK = {
    # Session auth only. DRF's default also enables BasicAuthentication, which
    # would expose every endpoint to password guessing against the break-glass
    # superuser (ModelBackend) — without rate limiting and bypassing CSRF.
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PAGINATION_CLASS": "common.pagination.StandardPagination",
    "PAGE_SIZE": 25,
    # Trusted proxies *in front of the app's peer*. uvicorn --proxy-headers
    # already rewrites REMOTE_ADDR to the client IP that Caddy (the edge proxy)
    # saw, so 0 is right: DRF then uses REMOTE_ADDR. DRF's default None would
    # trust a client-sent X-Forwarded-For and let anyone dodge the throttles.
    "NUM_PROXIES": _int_or_default("NUM_PROXIES", 0),
}

# Optional AI features via a LiteLLM proxy (basicbar_integrations.ai). Off
# unless fully configured; "enabled" is derived from these, not a flag.
AI_PROVIDER = os.environ.get("AI_PROVIDER", "none")  # "none" | "litellm"
AI_BASE_URL = os.environ.get("AI_BASE_URL", "")
AI_API_KEY = os.environ.get("AI_API_KEY", "")
AI_MODEL = os.environ.get("AI_MODEL", "")
AI_TIMEOUT = _int_or_default("AI_TIMEOUT", 30)
AI_MAX_TOKENS = _int_or_default("AI_MAX_TOKENS", 2000)
AI_DISABLE_THINKING = os.environ.get("AI_DISABLE_THINKING", "1") == "1"

# Optional machine translation for authored content
# (basicbar_integrations.translation_service). Off by default; an institution
# can self-host LibreTranslate (Apache-2.0) and point LIBRETRANSLATE_URL at it.
CONTENT_TRANSLATION_PROVIDER = os.environ.get(
    "CONTENT_TRANSLATION_PROVIDER", "none"
)  # "none" | "libretranslate"
LIBRETRANSLATE_URL = os.environ.get("LIBRETRANSLATE_URL", "")
LIBRETRANSLATE_API_KEY = os.environ.get("LIBRETRANSLATE_API_KEY", "")

# Public base URL of the SPA, used for links.
FRONTEND_BASE_URL = os.environ.get(
    "FRONTEND_BASE_URL", "http://localhost:5181"
)

# Public base URL used in mail links (manage page: <base>/r/<token>); its
# hostname also forms the ICS UID (<event uuid>@<host>).
TICKETBAR_PUBLIC_BASE_URL = os.environ.get(
    "TICKETBAR_PUBLIC_BASE_URL", "http://localhost:5181"
).rstrip("/")
TICKETBAR_START_HOUR_MIN = int(os.environ.get("TICKETBAR_START_HOUR_MIN", "6"))
TICKETBAR_START_HOUR_MAX = int(os.environ.get("TICKETBAR_START_HOUR_MAX", "22"))
TICKETBAR_MAIL_FROM = os.environ.get("TICKETBAR_MAIL_FROM", "ticketbar@localhost")

# Rate limits of the public registration API per client IP (DRF rate syntax).
TICKETBAR_THROTTLE_WRITE = os.environ.get("TICKETBAR_THROTTLE_WRITE", "60/hour")
TICKETBAR_THROTTLE_READ = os.environ.get("TICKETBAR_THROTTLE_READ", "300/hour")
# Polling for the result of a university login (every 2 s for up to 5 minutes).
TICKETBAR_THROTTLE_POLL = os.environ.get("TICKETBAR_THROTTLE_POLL", "600/hour")
# Machine-translation drafts per management account (POST /api/translate/).
TICKETBAR_THROTTLE_TRANSLATE = os.environ.get("TICKETBAR_THROTTLE_TRANSLATE", "300/hour")

# Outgoing mail (Django defaults when unset).
EMAIL_BACKEND = os.environ.get(
    "EMAIL_BACKEND", "django.core.mail.backends.smtp.EmailBackend"
)
EMAIL_HOST = os.environ.get("EMAIL_HOST", "localhost")
EMAIL_PORT = _int_or_default("EMAIL_PORT", 25)
EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = os.environ.get("EMAIL_USE_TLS", "0") == "1"
EMAIL_USE_SSL = os.environ.get("EMAIL_USE_SSL", "0") == "1"
# Mails go out synchronously in on_commit callbacks: never let a slow SMTP
# server hang the request.
EMAIL_TIMEOUT = _int_or_default("EMAIL_TIMEOUT", 10)

# --- Authentication / OIDC (basicbar-auth) ---
# OIDC is the primary login; Django's ModelBackend stays as a local dev /
# break-glass fallback (bootstrap superuser).
AUTHENTICATION_BACKENDS = [
    "basicbar_auth.oidc.OIDCBackend",
    "django.contrib.auth.backends.ModelBackend",
]

OIDC_RP_CLIENT_ID = os.environ.get("OIDC_RP_CLIENT_ID", "")
OIDC_RP_CLIENT_SECRET = os.environ.get("OIDC_RP_CLIENT_SECRET", "")
OIDC_RP_SIGN_ALGO = "RS256"
# Keep the ID token in the session so logout can send it as id_token_hint.
OIDC_STORE_ID_TOKEN = True

# Endpoints: set them explicitly, or set OIDC_OP_ISSUER to derive them from the
# provider's discovery document. Explicit values always win (needed for the
# local browser/backchannel split). Switching provider = change these env vars.
OIDC_OP_ISSUER = os.environ.get("OIDC_OP_ISSUER", "")
OIDC_OP_AUTHORIZATION_ENDPOINT = os.environ.get("OIDC_OP_AUTHORIZATION_ENDPOINT", "")
OIDC_OP_TOKEN_ENDPOINT = os.environ.get("OIDC_OP_TOKEN_ENDPOINT", "")
OIDC_OP_USER_ENDPOINT = os.environ.get("OIDC_OP_USER_ENDPOINT", "")
OIDC_OP_JWKS_ENDPOINT = os.environ.get("OIDC_OP_JWKS_ENDPOINT", "")
OIDC_OP_LOGOUT_ENDPOINT = os.environ.get("OIDC_OP_LOGOUT_ENDPOINT", "")

if OIDC_OP_ISSUER and not OIDC_OP_AUTHORIZATION_ENDPOINT:
    from basicbar_auth.discovery import discover_endpoints

    _discovered = discover_endpoints(OIDC_OP_ISSUER)
    OIDC_OP_AUTHORIZATION_ENDPOINT = _discovered.get("authorization_endpoint", "")
    OIDC_OP_TOKEN_ENDPOINT = OIDC_OP_TOKEN_ENDPOINT or _discovered.get("token_endpoint", "")
    OIDC_OP_USER_ENDPOINT = OIDC_OP_USER_ENDPOINT or _discovered.get("userinfo_endpoint", "")
    OIDC_OP_JWKS_ENDPOINT = OIDC_OP_JWKS_ENDPOINT or _discovered.get("jwks_uri", "")
    OIDC_OP_LOGOUT_ENDPOINT = OIDC_OP_LOGOUT_ENDPOINT or _discovered.get("end_session_endpoint", "")

# Fail fast in production: with an issuer configured but no endpoints (the
# discovery document was unreachable or incomplete — see the WARNING from
# basicbar_auth.discovery), every login would otherwise fail later with an
# opaque error. In DEBUG the dev stack may simply not have Keycloak up yet.
if OIDC_OP_ISSUER and not DEBUG and not (OIDC_OP_AUTHORIZATION_ENDPOINT and OIDC_OP_TOKEN_ENDPOINT):
    raise ImproperlyConfigured(
        f"OIDC_OP_ISSUER={OIDC_OP_ISSUER!r} is set, but the OIDC endpoints could not be "
        "resolved — the provider's discovery document was unreachable. Set the "
        "OIDC_OP_*_ENDPOINT variables explicitly or fix the issuer URL."
    )

OIDC_OP_LOGOUT_URL_METHOD = "basicbar_auth.oidc.provider_logout_url"

# Claim mapping (provider-agnostic; defaults are standard OIDC claim names).
OIDC_CLAIM_USERNAME = os.environ.get("OIDC_CLAIM_USERNAME", "preferred_username")
OIDC_CLAIM_EMAIL = os.environ.get("OIDC_CLAIM_EMAIL", "email")
OIDC_CLAIM_FIRST_NAME = os.environ.get("OIDC_CLAIM_FIRST_NAME", "given_name")
OIDC_CLAIM_LAST_NAME = os.environ.get("OIDC_CLAIM_LAST_NAME", "family_name")
# Group/role claim, and the group that grants Django admin (empty = disabled,
# admins then managed manually via Django admin / a createsuperuser account).
OIDC_GROUPS_CLAIM = os.environ.get("OIDC_GROUPS_CLAIM", "groups")
OIDC_ADMIN_GROUP = os.environ.get("OIDC_ADMIN_GROUP", "")
# Opt-in: heal re-issued IdP subjects (re-imported dev realm, realm migration)
# by matching on the username. Enable ONLY when the IdP never re-assigns
# usernames to different people — see basicbar-auth's operator notes.
OIDC_MATCH_BY_USERNAME_FALLBACK = (
    os.environ.get("OIDC_MATCH_BY_USERNAME_FALLBACK", "0") == "1"
)

# Where to send the browser after login/logout (the SPA).
LOGIN_REDIRECT_URL = os.environ.get(
    "OIDC_LOGIN_REDIRECT_URL", "http://localhost:5181/"
)
LOGOUT_REDIRECT_URL = os.environ.get(
    "OIDC_LOGOUT_REDIRECT_URL", "http://localhost:5181/"
)
# On a failed/declined login (incl. a silent prompt=none attempt with no IdP
# session) send the browser back to the SPA with a marker, so the landing page
# shows instead of erroring and does not retry the silent login.
LOGIN_REDIRECT_URL_FAILURE = LOGIN_REDIRECT_URL.rstrip("/") + "/?sso=failed"
