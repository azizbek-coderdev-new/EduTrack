"""Fail-fast validation for production deployment settings.

This module intentionally uses only the Python standard library so it can be
unit-tested without importing Django settings or connecting to infrastructure.
"""
from urllib.parse import urlsplit


_PLACEHOLDER_SECRETS = {
    "change-this",
    "your-password",
    "replace-this",
    "replace-with",
    "changeme",
    "dev-only",
}
_LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


def _is_placeholder_host(host):
    host = str(host or "").strip().lower()
    return (
        host in _LOCAL_HOSTS
        or host == "example.com"
        or host.endswith((".example.com", ".example", ".invalid", ".local"))
    )


_SMTP_BACKEND = "django.core.mail.backends.smtp.EmailBackend"


def production_configuration_errors(config):
    """Return human-readable errors for an unsafe/incomplete production config."""
    errors = []

    secret_key = str(config.get("SECRET_KEY", "")).strip()
    if len(secret_key) < 50 or any(token in secret_key.lower() for token in _PLACEHOLDER_SECRETS):
        errors.append("SECRET_KEY kamida 50 belgidan iborat, tasodifiy va placeholder bo'lmagan qiymat bo'lishi kerak.")

    if bool(config.get("DEBUG", False)):
        errors.append("DEBUG production muhitida False bo'lishi kerak.")

    if not bool(config.get("CLAMAV_ENABLED", False)):
        errors.append("Production uploadlari uchun CLAMAV_ENABLED=True talab qilinadi; skanersiz fayllar karantinda qoladi.")
    clamav_host = str(config.get("CLAMAV_HOST", "")).strip().lower()
    if not clamav_host or _is_placeholder_host(clamav_host):
        errors.append("CLAMAV_HOST production ClamAV servisining yaroqli ichki hostname qiymati bo'lishi kerak.")
    try:
        clamav_port = int(config.get("CLAMAV_PORT", 3310))
    except (TypeError, ValueError):
        clamav_port = 0
    if not 1 <= clamav_port <= 65535:
        errors.append("CLAMAV_PORT 1 va 65535 oralig'ida bo'lishi kerak.")
    try:
        clamav_timeout = float(config.get("CLAMAV_TIMEOUT", 3))
    except (TypeError, ValueError):
        clamav_timeout = 0
    if not 1 <= clamav_timeout <= 30:
        errors.append("CLAMAV_TIMEOUT 1 va 30 soniya oralig'ida bo'lishi kerak.")
    try:
        scan_max_size = int(config.get("FILE_SCAN_MAX_SIZE", 10 * 1024 * 1024))
    except (TypeError, ValueError):
        scan_max_size = 0
    if not 10 * 1024 * 1024 <= scan_max_size <= 50 * 1024 * 1024:
        errors.append("FILE_SCAN_MAX_SIZE 10 MB va 50 MB oralig'ida bo'lishi kerak.")

    if str(config.get("DB_ENGINE", "")).lower() != "postgresql":
        errors.append("Production uchun DB_ENGINE=postgresql talab qilinadi.")
    for db_field in ("DB_NAME", "DB_USER", "DB_HOST"):
        if not str(config.get(db_field, "")).strip():
            errors.append(f"{db_field} production database sozlamasida bo'sh bo'lmasligi kerak.")
    if str(config.get("DB_SSLMODE", "prefer")).lower() not in {"disable", "allow", "prefer", "require", "verify-ca", "verify-full"}:
        errors.append("DB_SSLMODE PostgreSQL uchun ruxsat etilgan qiymatlardan biri bo'lishi kerak.")
    try:
        db_connect_timeout = int(config.get("DB_CONNECT_TIMEOUT", 5))
    except (TypeError, ValueError):
        db_connect_timeout = 0
    if not 1 <= db_connect_timeout <= 60:
        errors.append("DB_CONNECT_TIMEOUT 1 va 60 soniya oralig'ida bo'lishi kerak.")

    db_password = str(config.get("DB_PASSWORD", "")).strip()
    if len(db_password) < 24 or any(token in db_password.lower() for token in _PLACEHOLDER_SECRETS):
        errors.append("DB_PASSWORD kamida 24 belgidan iborat kuchli qiymat bo'lishi kerak.")

    hosts = [str(host).strip().lower() for host in config.get("ALLOWED_HOSTS", []) if str(host).strip()]
    public_hosts = [host for host in hosts if host not in _LOCAL_HOSTS]
    if not public_hosts or "*" in hosts:
        errors.append("ALLOWED_HOSTS ichida kamida bitta aniq public hostname bo'lishi va '*' ishlatilmasligi kerak.")
    if any(_is_placeholder_host(host) for host in public_hosts):
        errors.append("ALLOWED_HOSTS ichida namunaviy/placeholder domen qolmasligi kerak.")
    if any("://" in host or "/" in host for host in hosts):
        errors.append("ALLOWED_HOSTS faqat hostname saqlashi kerak; scheme yoki path kiritmang.")

    frontend_url = str(config.get("FRONTEND_BASE_URL", "")).strip()
    try:
        parsed_frontend_url = urlsplit(frontend_url)
    except ValueError:
        parsed_frontend_url = urlsplit("")
    frontend_host = (parsed_frontend_url.hostname or "").lower()
    if parsed_frontend_url.scheme != "https" or not parsed_frontend_url.netloc:
        errors.append("FRONTEND_BASE_URL production'da https:// bilan boshlanadigan to'liq URL bo'lishi kerak.")
    if parsed_frontend_url.username or parsed_frontend_url.password:
        errors.append("FRONTEND_BASE_URL ichida login/parol saqlamang.")
    if _is_placeholder_host(frontend_host):
        errors.append("FRONTEND_BASE_URL ichida public production domeni bo'lishi kerak; localhost/placeholder domen mumkin emas.")

    if str(config.get("EMAIL_BACKEND", "")) != _SMTP_BACKEND:
        errors.append("Production uchun SMTP EMAIL_BACKEND sozlanishi kerak; console backend faqat development uchun.")
    email_host_value = str(config.get("EMAIL_HOST", "")).strip().lower()
    if not email_host_value or _is_placeholder_host(email_host_value):
        errors.append("EMAIL_HOST haqiqiy SMTP serveri bilan to'ldirilishi kerak; localhost/namunaviy host qoldirilmasin.")
    try:
        email_port = int(config.get("EMAIL_PORT", 0))
    except (TypeError, ValueError):
        email_port = 0
    if not 1 <= email_port <= 65535:
        errors.append("EMAIL_PORT 1 va 65535 oralig'idagi yaroqli port bo'lishi kerak.")
    from_email = str(config.get("DEFAULT_FROM_EMAIL", "")).strip()
    if not from_email or "@" not in from_email or "@example.com" in from_email.lower() or "@edutrack.local" in from_email.lower():
        errors.append("DEFAULT_FROM_EMAIL production domenidagi haqiqiy jo'natuvchi manzil bo'lishi kerak.")
    email_user = str(config.get("EMAIL_HOST_USER", "")).strip()
    email_password = str(config.get("EMAIL_HOST_PASSWORD", "")).strip()
    if bool(email_user) != bool(email_password):
        errors.append("SMTP autentifikatsiyasi ishlatilsa, EMAIL_HOST_USER va EMAIL_HOST_PASSWORD ikkalasi ham berilishi kerak.")
    if any(token in email_user.lower() for token in _PLACEHOLDER_SECRETS) or any(token in email_password.lower() for token in _PLACEHOLDER_SECRETS):
        errors.append("SMTP hisob ma'lumotlarida placeholder qiymatlar qolmasligi kerak.")
    if bool(config.get("EMAIL_USE_TLS", False)) and bool(config.get("EMAIL_USE_SSL", False)):
        errors.append("EMAIL_USE_TLS va EMAIL_USE_SSL bir vaqtda True bo'lishi mumkin emas.")

    if not bool(config.get("SECURE_SSL_REDIRECT", False)):
        errors.append("Production HTTPS reverse proxy uchun SECURE_SSL_REDIRECT=True bo'lishi kerak.")
    try:
        hsts_seconds = int(config.get("SECURE_HSTS_SECONDS", 0))
    except (TypeError, ValueError):
        hsts_seconds = 0
    if hsts_seconds < 31_536_000:
        errors.append("SECURE_HSTS_SECONDS production'da kamida 31536000 (1 yil) bo'lishi kerak.")
    if str(config.get("SECURE_PROXY_SSL_HEADER", "")) != "HTTP_X_FORWARDED_PROTO":
        errors.append("TLS reverse proxy uchun SECURE_PROXY_SSL_HEADER=HTTP_X_FORWARDED_PROTO talab qilinadi.")
    if not bool(config.get("SESSION_COOKIE_SECURE", False)):
        errors.append("SESSION_COOKIE_SECURE=True bo'lishi kerak.")
    if not bool(config.get("CSRF_COOKIE_SECURE", False)):
        errors.append("CSRF_COOKIE_SECURE=True bo'lishi kerak.")

    trusted_origins = config.get("CSRF_TRUSTED_ORIGINS", [])
    allowed_public_hosts = set(public_hosts)
    for origin in trusted_origins:
        try:
            parsed_origin = urlsplit(str(origin).strip())
        except ValueError:
            parsed_origin = urlsplit("")
        if parsed_origin.scheme != "https" or not parsed_origin.netloc:
            errors.append("Production CSRF_TRUSTED_ORIGINS qiymatlari faqat https:// originlardan iborat bo'lishi kerak.")
            break
        if _is_placeholder_host(parsed_origin.hostname):
            errors.append("CSRF_TRUSTED_ORIGINS ichida localhost yoki namunaviy domen qolmasligi kerak.")
            break
        if (parsed_origin.hostname or "").lower() not in allowed_public_hosts:
            errors.append("CSRF_TRUSTED_ORIGINS hosti ALLOWED_HOSTS ichidagi public hostname bilan mos bo'lishi kerak.")
            break

    return errors
