"""Settings. Everything deployment-specific comes from the environment."""

import os
import tempfile
from pathlib import Path

import dj_database_url
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent
env = os.environ.get

DEBUG = env("DEBUG", "false").lower() == "true"
SECRET_KEY = env("SECRET_KEY", "")
if not SECRET_KEY:
    if not DEBUG:
        raise ImproperlyConfigured("Set SECRET_KEY (or DEBUG=true for local work).")
    SECRET_KEY = "local-development-only"

ALLOWED_HOSTS = env("ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
# Vercel injects the deployment's hostnames (without a scheme).
ALLOWED_HOSTS += [
    host
    for name in ("VERCEL_URL", "VERCEL_BRANCH_URL", "VERCEL_PROJECT_PRODUCTION_URL")
    if (host := env(name))
]

# Django is a pure API: no admin, sessions, auth or static files.
INSTALLED_APPS = [
    "rest_framework",
    "drf_spectacular",
    "corsheaders",
    "planner",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.gzip.GZipMiddleware",  # route geometry compresses very well
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
TEMPLATES = [
    {"BACKEND": "django.template.backends.django.DjangoTemplates", "APP_DIRS": True}
]

DATABASES = {
    "default": dj_database_url.config(default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}")
}
# Serverless: open a connection per request and never hold one idle. Poolers such
# as Neon's PgBouncer do not support server-side cursors, which nothing here uses.
DATABASES["default"]["CONN_MAX_AGE"] = int(env("CONN_MAX_AGE", "0"))
DATABASES["default"]["DISABLE_SERVER_SIDE_CURSORS"] = True
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# File cache by default so all gunicorn workers share cached routes.
if env("REDIS_URL"):
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.redis.RedisCache",
            "LOCATION": env("REDIS_URL"),
        }
    }
else:
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.filebased.FileBasedCache",
            "LOCATION": env("CACHE_DIR", str(Path(tempfile.gettempdir()) / "fuelroute-cache")),
        }
    }

USE_TZ = True
STATIC_URL = "static/"  # only referenced by the Swagger UI page

# HSTS is opt-in because it is hard to undo; the host (e.g. Render) redirects HTTP.
SECURE_HSTS_SECONDS = int(env("SECURE_HSTS_SECONDS", "0"))
SECURE_SSL_REDIRECT = env("SECURE_SSL_REDIRECT", "false").lower() == "true"
# No cookies or sessions exist, so there is nothing for CSRF to protect.
# Subdomain and preload HSTS would be wrong on a shared host domain.
SILENCED_SYSTEM_CHECKS = ["security.W003", "security.W005", "security.W021"]
if not SECURE_SSL_REDIRECT:
    SILENCED_SYSTEM_CHECKS.append("security.W008")
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
# OpenStreetMap tile servers refuse requests with no Referer; Django's default
# "same-origin" policy would leave the map blank.
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"
# The React client is a separate site. List its origin(s), comma-separated.
CORS_ALLOWED_ORIGINS = [
    origin.strip()
    for origin in env(
        "CORS_ALLOWED_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173" if DEBUG else "",
    ).split(",")
    if origin.strip()
]
# Optional, e.g. r"^https://fuelroute-client-.*\.vercel\.app$" for preview deployments.
CORS_ALLOWED_ORIGIN_REGEXES = [r for r in [env("CORS_ALLOWED_ORIGIN_REGEX")] if r]
CORS_ALLOW_HEADERS = ["content-type", "x-api-key"]

API_KEY = env("API_KEY", "")

# "auto" uses PostGIS when the database has it, else an in-memory index.
STATION_BACKEND = env("STATION_BACKEND", "auto")
if STATION_BACKEND not in {"auto", "memory", "postgis"}:
    raise ImproperlyConfigured("STATION_BACKEND must be auto, memory or postgis.")

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [],
    "UNAUTHENTICATED_USER": None,
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
    "DEFAULT_THROTTLE_CLASSES": ["rest_framework.throttling.AnonRateThrottle"],
    "NUM_PROXIES": int(env("NUM_PROXIES")) if env("NUM_PROXIES") else None,
    "DEFAULT_THROTTLE_RATES": {"anon": env("THROTTLE_RATE", "60/min")},
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 50,
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "EXCEPTION_HANDLER": "planner.api.errors.exception_handler",
}
SWAGGER_UI_DIST = env("SWAGGER_UI_DIST") or "https://cdn.jsdelivr.net/npm/swagger-ui-dist@5.17.14"
SPECTACULAR_SETTINGS = {
    "TITLE": "Fuel Route API",
    "DESCRIPTION": "Cost-optimal refuelling plans for road trips within the USA.",
    "VERSION": "1.0.0",
    "CONTACT": {"name": "Fuel Route API"},
    "SERVE_INCLUDE_SCHEMA": False,
    # Pinned CDN build; override SWAGGER_UI_DIST to self-host or work offline.
    "SWAGGER_UI_DIST": SWAGGER_UI_DIST,
    "SWAGGER_UI_FAVICON_HREF": f"{SWAGGER_UI_DIST}/favicon-32x32.png",
    "SWAGGER_UI_SETTINGS": {
        "persistAuthorization": True,
        "displayRequestDuration": True,
        "tryItOutEnabled": True,
        "docExpansion": "list",
    },
    # Only enforced when the server has API_KEY set; Authorize unlocks it.
    "APPEND_COMPONENTS": {
        "securitySchemes": {"ApiKeyAuth": {"type": "apiKey", "in": "header", "name": "X-API-Key"}}
    },
    "SECURITY": [{}, {"ApiKeyAuth": []}],
}

# Fixed by the vehicle specification.
VEHICLE_MAX_RANGE_MILES = 500
VEHICLE_MPG = 10

DEFAULT_STOP_PENALTY_USD = float(env("DEFAULT_STOP_PENALTY_USD", "5"))
DEFAULT_CORRIDOR_MILES = float(env("DEFAULT_CORRIDOR_MILES", "10"))
DEPARTURE_RADIUS_MILES = 25

OSRM_BASE_URL = env("OSRM_BASE_URL", "https://router.project-osrm.org")
NOMINATIM_BASE_URL = env("NOMINATIM_BASE_URL", "https://nominatim.openstreetmap.org")
HTTP_USER_AGENT = env("HTTP_USER_AGENT", "fuelroute/1.0 (route planning demo)")
HTTP_TIMEOUT_SECONDS = float(env("HTTP_TIMEOUT_SECONDS", "10"))
ROUTE_CACHE_SECONDS = 60 * 60 * 24
GEOCODE_CACHE_SECONDS = 60 * 60 * 24 * 30

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "loggers": {"planner": {"handlers": ["console"], "level": env("LOG_LEVEL", "INFO")}},
}
