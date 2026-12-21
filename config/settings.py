from pathlib import Path
import os
from dotenv import load_dotenv
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-change-this-secret-key")
DEBUG = os.getenv("DEBUG", "False").lower() == "true"
if not DEBUG and (not SECRET_KEY or "replace-this" in SECRET_KEY or "dev-only" in SECRET_KEY):
    raise ImproperlyConfigured("Production muhitida kuchli SECRET_KEY .env orqali berilishi shart.")
ALLOWED_HOSTS = [host.strip() for host in os.getenv("ALLOWED_HOSTS", "127.0.0.1,localhost").split(",") if host.strip()]
# Keep the internal readiness probe valid even when public hostnames are used.
for _internal_host in ("127.0.0.1", "localhost"):
    if _internal_host not in ALLOWED_HOSTS:
        ALLOWED_HOSTS.append(_internal_host)

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "accounts",
    "academics",
    "assignments",
    "dashboard",
    "api",
    "learning",
]

MIDDLEWARE = [
    "api.middleware.RequestAuditMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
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
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

if os.getenv("DB_ENGINE", "sqlite").lower() == "postgresql":
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": os.getenv("DB_NAME", "edutrack"),
            "USER": os.getenv("DB_USER", "edutrack"),
            "PASSWORD": os.getenv("DB_PASSWORD", "change-this-password"),
            "HOST": os.getenv("DB_HOST", "127.0.0.1"),
            "PORT": os.getenv("DB_PORT", "5432"),
            "CONN_MAX_AGE": 60,
            "CONN_HEALTH_CHECKS": True,
            "OPTIONS": {
                "connect_timeout": int(os.getenv("DB_CONNECT_TIMEOUT", "5")),
                "sslmode": os.getenv("DB_SSLMODE", "prefer"),
            },
        }
    }
else:
    DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "db.sqlite3"}}

AUTH_USER_MODEL = "accounts.User"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "uz-latn"
TIME_ZONE = "Asia/Tashkent"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        "BACKEND": (
            "whitenoise.storage.CompressedStaticFilesStorage"
            if not DEBUG else "django.contrib.staticfiles.storage.StaticFilesStorage"
        )
    },
}
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "dashboard:index"
LOGOUT_REDIRECT_URL = "login"

SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_HTTPONLY = True
CSRF_COOKIE_SAMESITE = "Lax"
X_FRAME_OPTIONS = "DENY"
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
SECURE_CROSS_ORIGIN_OPENER_POLICY = "same-origin"
SECURE_SSL_REDIRECT = os.getenv("SECURE_SSL_REDIRECT", "False" if DEBUG else "True").lower() == "true"
# In production, cookies must only travel over HTTPS even when the redirect
# is handled by a reverse proxy or the hosting platform.
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG
SECURE_HSTS_SECONDS = int(os.getenv("SECURE_HSTS_SECONDS", "0" if DEBUG else "31536000"))
SECURE_HSTS_INCLUDE_SUBDOMAINS = os.getenv("SECURE_HSTS_INCLUDE_SUBDOMAINS", "False").lower() == "true"
SECURE_HSTS_PRELOAD = os.getenv("SECURE_HSTS_PRELOAD", "False").lower() == "true"
CSRF_TRUSTED_ORIGINS = [origin.strip() for origin in os.getenv("CSRF_TRUSTED_ORIGINS", "").split(",") if origin.strip()]
if DEBUG:
    CSRF_TRUSTED_ORIGINS += ["http://localhost:5173", "http://127.0.0.1:5173"]
if os.getenv("USE_X_FORWARDED_HOST", "False").lower() == "true":
    USE_X_FORWARDED_HOST = True
if os.getenv("SECURE_PROXY_SSL_HEADER"):
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

FILE_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024
DATA_UPLOAD_MAX_MEMORY_SIZE = 12 * 1024 * 1024
# User uploads stay quarantined unless ClamAV explicitly confirms them clean.
CLAMAV_ENABLED = os.getenv("CLAMAV_ENABLED", "False").strip().lower() in {"1", "true", "yes", "on"}
CLAMAV_HOST = os.getenv("CLAMAV_HOST", "127.0.0.1")
CLAMAV_PORT = int(os.getenv("CLAMAV_PORT", "3310"))
CLAMAV_TIMEOUT = float(os.getenv("CLAMAV_TIMEOUT", "3.0"))
CLAMAV_CHUNK_SIZE = int(os.getenv("CLAMAV_CHUNK_SIZE", str(64 * 1024)))
FILE_SCAN_MAX_SIZE = int(os.getenv("FILE_SCAN_MAX_SIZE", str(10 * 1024 * 1024)))
EMAIL_BACKEND = os.getenv("EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend")
EMAIL_HOST = os.getenv("EMAIL_HOST", "localhost")
EMAIL_PORT = int(os.getenv("EMAIL_PORT", "25"))
EMAIL_HOST_USER = os.getenv("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.getenv("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = os.getenv("EMAIL_USE_TLS", "False").lower() == "true"
EMAIL_USE_SSL = os.getenv("EMAIL_USE_SSL", "False").lower() == "true"
EMAIL_TIMEOUT = int(os.getenv("EMAIL_TIMEOUT", "10"))
DEFAULT_FROM_EMAIL = os.getenv("DEFAULT_FROM_EMAIL", "EduTrack <noreply@edutrack.local>")
FRONTEND_BASE_URL = os.getenv("FRONTEND_BASE_URL", "http://127.0.0.1:5173")
PASSWORD_RESET_TIMEOUT = int(os.getenv("PASSWORD_RESET_TIMEOUT", "3600"))


# Production must fail closed rather than silently starting with weak secrets,
# SQLite, console email, or an HTTP-only deployment configuration.
if not DEBUG:
    from config.production import production_configuration_errors

    _production_errors = production_configuration_errors({
        "SECRET_KEY": SECRET_KEY,
        "DEBUG": DEBUG,
        "DB_ENGINE": os.getenv("DB_ENGINE", "sqlite"),
        "DB_NAME": os.getenv("DB_NAME", ""),
        "DB_USER": os.getenv("DB_USER", ""),
        "DB_HOST": os.getenv("DB_HOST", ""),
        "DB_SSLMODE": os.getenv("DB_SSLMODE", "prefer"),
        "DB_CONNECT_TIMEOUT": os.getenv("DB_CONNECT_TIMEOUT", "5"),
        "DB_PASSWORD": os.getenv("DB_PASSWORD", ""),
        "ALLOWED_HOSTS": ALLOWED_HOSTS,
        "FRONTEND_BASE_URL": FRONTEND_BASE_URL,
        "EMAIL_BACKEND": EMAIL_BACKEND,
        "EMAIL_HOST": EMAIL_HOST,
        "EMAIL_PORT": EMAIL_PORT,
        "EMAIL_HOST_USER": EMAIL_HOST_USER,
        "EMAIL_HOST_PASSWORD": EMAIL_HOST_PASSWORD,
        "EMAIL_USE_TLS": EMAIL_USE_TLS,
        "EMAIL_USE_SSL": EMAIL_USE_SSL,
        "DEFAULT_FROM_EMAIL": DEFAULT_FROM_EMAIL,
        "SECURE_SSL_REDIRECT": SECURE_SSL_REDIRECT,
        "SECURE_HSTS_SECONDS": SECURE_HSTS_SECONDS,
        "SECURE_PROXY_SSL_HEADER": os.getenv("SECURE_PROXY_SSL_HEADER", ""),
        "SESSION_COOKIE_SECURE": SESSION_COOKIE_SECURE,
        "CSRF_COOKIE_SECURE": CSRF_COOKIE_SECURE,
        "CSRF_TRUSTED_ORIGINS": CSRF_TRUSTED_ORIGINS,
        "CLAMAV_ENABLED": CLAMAV_ENABLED,
        "CLAMAV_HOST": CLAMAV_HOST,
        "CLAMAV_PORT": CLAMAV_PORT,
        "CLAMAV_TIMEOUT": CLAMAV_TIMEOUT,
        "FILE_SCAN_MAX_SIZE": FILE_SCAN_MAX_SIZE,
    })
    if _production_errors:
        raise ImproperlyConfigured(
            "Production configuration is incomplete or unsafe:\n- " + "\n- ".join(_production_errors)
        )

# Audit metadata for mutating API requests; request bodies are never stored.
AUDIT_LOG_ENABLED = os.getenv("AUDIT_LOG_ENABLED", "True").strip().lower() in {"1", "true", "yes", "on"}
try:
    AUDIT_LOG_RETENTION_DAYS = int(os.getenv("AUDIT_LOG_RETENTION_DAYS", "180"))
except ValueError as exc:
    raise ImproperlyConfigured("AUDIT_LOG_RETENTION_DAYS butun son bo‘lishi kerak.") from exc
if not 30 <= AUDIT_LOG_RETENTION_DAYS <= 3650:
    raise ImproperlyConfigured("AUDIT_LOG_RETENTION_DAYS 30–3650 oralig‘ida bo‘lishi kerak.")


# Structured stdout logs are suitable for Docker, systemd and log collectors.
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"json": {"()": "config.structured_logging.JSONFormatter"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "json"}},
    "root": {"handlers": ["console"], "level": LOG_LEVEL},
    "loggers": {
        "django.request": {"handlers": ["console"], "level": "WARNING", "propagate": False},
        "django.security": {"handlers": ["console"], "level": "WARNING", "propagate": False},
    },
}

# Scheduled operational monitoring; no alert recipients are assumed by default.
OPS_ALERT_EMAILS = [value.strip() for value in os.getenv("OPS_ALERT_EMAILS", "").split(",") if value.strip()]
OPS_ALERT_COOLDOWN_MINUTES = int(os.getenv("OPS_ALERT_COOLDOWN_MINUTES", "60"))
OPS_DISK_FREE_MIN_MB = int(os.getenv("OPS_DISK_FREE_MIN_MB", "1024"))
OPS_PENDING_UPLOAD_MAX = int(os.getenv("OPS_PENDING_UPLOAD_MAX", "100"))
OPS_PENDING_AGE_MINUTES = int(os.getenv("OPS_PENDING_AGE_MINUTES", "30"))
OPS_ALERT_EMAIL_ENABLED = os.getenv("OPS_ALERT_EMAIL_ENABLED", "False").strip().lower() in {"1", "true", "yes", "on"}
BACKUP_ROOT = Path(os.getenv("EDUTRACK_BACKUP_DIR", str(BASE_DIR / "backups"))).expanduser()
if not BACKUP_ROOT.is_absolute():
    BACKUP_ROOT = BASE_DIR / BACKUP_ROOT
BACKUP_ROOT = BACKUP_ROOT.resolve()
BACKUP_MAX_UNCOMPRESSED_BYTES = int(os.getenv("BACKUP_MAX_UNCOMPRESSED_BYTES", str(20 * 1024 * 1024 * 1024)))
BACKUP_RETENTION_DAYS = int(os.getenv("BACKUP_RETENTION_DAYS", "30"))
BACKUP_RETENTION_MAX_COUNT = int(os.getenv("BACKUP_RETENTION_MAX_COUNT", "30"))
OPS_BACKUP_MAX_AGE_HOURS = int(os.getenv("OPS_BACKUP_MAX_AGE_HOURS", "48"))
if OPS_ALERT_COOLDOWN_MINUTES < 5 or OPS_ALERT_COOLDOWN_MINUTES > 10080:
    raise ImproperlyConfigured("OPS_ALERT_COOLDOWN_MINUTES 5–10080 oralig'ida bo'lishi kerak.")
if OPS_DISK_FREE_MIN_MB < 0 or OPS_PENDING_UPLOAD_MAX < 1 or OPS_PENDING_AGE_MINUTES < 1:
    raise ImproperlyConfigured("Operatsion monitoring chegaralari musbat qiymatda bo'lishi kerak.")
if BACKUP_MAX_UNCOMPRESSED_BYTES < 1024 * 1024:
    raise ImproperlyConfigured("BACKUP_MAX_UNCOMPRESSED_BYTES kamida 1 MiB bo'lishi kerak.")
if BACKUP_RETENTION_DAYS < 1 or BACKUP_RETENTION_DAYS > 3650 or BACKUP_RETENTION_MAX_COUNT < 1 or BACKUP_RETENTION_MAX_COUNT > 10000:
    raise ImproperlyConfigured("Backup retention chegaralari yaroqsiz.")
if OPS_BACKUP_MAX_AGE_HOURS < 1 or OPS_BACKUP_MAX_AGE_HOURS > 8760:
    raise ImproperlyConfigured("OPS_BACKUP_MAX_AGE_HOURS 1–8760 oralig'ida bo'lishi kerak.")
if OPS_ALERT_EMAIL_ENABLED and not OPS_ALERT_EMAILS:
    raise ImproperlyConfigured("OPS_ALERT_EMAIL_ENABLED=True bo'lsa OPS_ALERT_EMAILS ham ko'rsatilishi shart.")
