"""Helpers for serving uploaded files only after view-level authorization."""
from pathlib import Path

from django.http import FileResponse, Http404, HttpResponse


def private_download(file_field, *, scan_status="PENDING"):
    """Return a safe attachment response for a stored FileField.

    Media files are deliberately not exposed through a public /media/ route.
    Callers must authorize the requesting user before using this helper.
    """
    if not file_field or not getattr(file_field, "name", ""):
        raise Http404("Fayl topilmadi.")
    if scan_status != "CLEAN":
        response = HttpResponse(
            "Fayl xavfsizlik tekshiruvidan o‘tmaguncha yuklab olinmaydi.",
            status=423,
            content_type="text/plain; charset=utf-8",
        )
        response["Cache-Control"] = "private, no-store, max-age=0"
        response["Pragma"] = "no-cache"
        response["X-Content-Type-Options"] = "nosniff"
        return response

    try:
        handle = file_field.open("rb")
    except (FileNotFoundError, OSError, ValueError):
        raise Http404("Fayl serverda mavjud emas.")

    response = FileResponse(
        handle,
        as_attachment=True,
        filename=Path(file_field.name).name,
        content_type="application/octet-stream",
    )
    response["Cache-Control"] = "private, no-store, max-age=0"
    response["Pragma"] = "no-cache"
    response["X-Content-Type-Options"] = "nosniff"
    return response
