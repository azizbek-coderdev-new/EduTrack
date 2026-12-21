"""Reusable admin action for manual upload rescanning."""
from django.contrib import messages

from config.malware_scanning import mark_file_pending, scan_model_file


def rescan_selected_uploads(modeladmin, request, queryset):
    scanned = clean = infected = failed = 0
    field_name = modeladmin.scan_file_field
    for pk in queryset.values_list("pk", flat=True).iterator():
        mark_file_pending(modeladmin.model, pk)
        result = scan_model_file(modeladmin.model, pk, field_name)
        scanned += 1
        if result.status == "CLEAN":
            clean += 1
        elif result.status == "INFECTED":
            infected += 1
        else:
            failed += 1
    modeladmin.message_user(
        request,
        f"Skanerlandi: {scanned}; xavfsiz: {clean}; zararli: {infected}; xato/karantinda: {failed}.",
        level=messages.WARNING if infected or failed else messages.SUCCESS,
    )


rescan_selected_uploads.short_description = "Tanlangan fayllarni ClamAV orqali qayta tekshirish"
