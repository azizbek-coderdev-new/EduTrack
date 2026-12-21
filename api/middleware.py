import logging
import uuid
from time import perf_counter

from django.conf import settings
from django.utils.cache import patch_vary_headers

logger = logging.getLogger(__name__)


class RequestAuditMiddleware:
    """Attach a correlation ID and audit API writes without capturing secrets."""

    WRITE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
    API_PREFIX = "/api/v1/"
    EXCLUDED_PATHS = {"/api/v1/auth/csrf/"}

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.request_id = uuid.uuid4()
        started = perf_counter()
        try:
            response = self.get_response(request)
        except Exception:
            logger.exception(
                "request_failed",
                extra={
                    "request_id": request.request_id, "event": "request_failed",
                    "duration_ms": (perf_counter() - started) * 1000,
                    "method": request.method, "path": request.path,
                },
            )
            raise
        duration_ms = (perf_counter() - started) * 1000
        response["X-Request-ID"] = str(request.request_id)
        log_level = logging.WARNING if response.status_code >= 500 else logging.INFO
        logger.log(
            log_level,
            "request_completed",
            extra={
                "request_id": request.request_id,
                "event": "request_completed",
                "status_code": response.status_code,
                "duration_ms": duration_ms,
                "method": request.method,
                "path": request.path,
            },
        )
        if request.path.startswith(self.API_PREFIX):
            # API responses may contain grades, attendance, profile data or
            # notifications. Never allow browsers/shared proxies to cache them.
            response["Cache-Control"] = "private, no-store, max-age=0"
            response["Pragma"] = "no-cache"
            patch_vary_headers(response, ("Cookie",))

        if (
            getattr(settings, "AUDIT_LOG_ENABLED", True)
            and request.method in self.WRITE_METHODS
            and request.path.startswith(self.API_PREFIX)
            and request.path not in self.EXCLUDED_PATHS
            and not request.path.startswith("/api/v1/auth/")
        ):
            try:
                from .models import AuditEvent

                actor = getattr(request, "user", None)
                actor_id = getattr(actor, "pk", None) if getattr(actor, "is_authenticated", False) else None
                AuditEvent.objects.create(
                    request_id=request.request_id,
                    actor_id=actor_id,
                    method=request.method,
                    path=request.path[:255],
                    status_code=response.status_code,
                )
            except Exception:
                # Audit storage failure must not turn a successful business request
                # into a 500. It is still visible in server logs for operators.
                logger.exception("Could not persist API audit event request_id=%s", request.request_id)

        return response
