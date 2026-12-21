"""Delete replaced or removed private uploads after database transactions commit.

Django intentionally does not delete FileField blobs when a model row is
removed. These receivers prevent stale private media from accumulating while
ensuring a rollback never deletes a file that is still referenced.
"""
from django.conf import settings
from django.db import transaction
from django.db.models.signals import post_delete, post_save, pre_save


def register_file_field_cleanup(model, field_name, *, dispatch_uid):
    storage = model._meta.get_field(field_name).storage

    def delete_if_unreferenced(name, *, exclude_pk=None):
        if not name:
            return
        references = model._base_manager.filter(**{field_name: name})
        if exclude_pk is not None:
            references = references.exclude(pk=exclude_pk)
        if not references.exists():
            storage.delete(name)

    def remember_previous_file(sender, instance, **kwargs):
        if kwargs.get("raw"):
            return
        update_fields = kwargs.get("update_fields")
        if update_fields is not None and field_name not in update_fields:
            return

        previous_name = ""
        if instance.pk:
            previous = sender._base_manager.filter(pk=instance.pk).values_list(field_name, flat=True).first()
            previous_name = previous or ""
        current_file = getattr(instance, field_name, None)
        current_name = getattr(current_file, "name", "") or ""
        setattr(instance, f"_previous_{field_name}_name", previous_name)

        # Persist quarantine before the row becomes visible to concurrent readers.
        # Post-save performs the potentially slow ClamAV scan.
        if hasattr(instance, "scan_status"):
            if current_name and previous_name != current_name:
                instance.scan_status = "PENDING"
                instance.scan_scanned_at = None
                instance.scan_engine = ""
                instance.scan_detail = "Tekshiruv navbatida."
                if instance.pk:
                    # Update the existing row before the FileField's SQL update.
                    # This closes the autocommit gap where a replaced file could
                    # otherwise briefly inherit the previous file's CLEAN state.
                    sender._base_manager.filter(pk=instance.pk).update(
                        scan_status="PENDING", scan_scanned_at=None,
                        scan_engine="", scan_detail="Tekshiruv navbatida.",
                    )
            elif not current_name:
                instance.scan_status = "CLEAN"
                instance.scan_scanned_at = None
                instance.scan_engine = ""
                instance.scan_detail = ""

    def delete_replaced_file(sender, instance, **kwargs):
        previous_name = getattr(instance, f"_previous_{field_name}_name", "")
        update_fields = kwargs.get("update_fields")
        if kwargs.get("raw") or (update_fields is not None and field_name not in update_fields):
            if hasattr(instance, f"_previous_{field_name}_name"):
                delattr(instance, f"_previous_{field_name}_name")
            return
        current_file = getattr(instance, field_name, None)
        current_name = getattr(current_file, "name", "") or ""
        if previous_name and previous_name != current_name:
            transaction.on_commit(
                lambda name=previous_name, pk=instance.pk: delete_if_unreferenced(name, exclude_pk=pk)
            )
        if hasattr(instance, "scan_status") and (previous_name != current_name or not current_name):
            # Quarantine every newly uploaded/replaced file before it can be served.
            from config.malware_scanning import mark_file_pending, scan_model_file
            if current_name:
                mark_file_pending(sender, instance.pk)
                if settings.CLAMAV_ENABLED:
                    scan_model_file(sender, instance.pk, field_name)
                    instance.refresh_from_db(fields=["scan_status", "scan_scanned_at", "scan_engine", "scan_detail"])
            else:
                sender._base_manager.filter(pk=instance.pk).update(
                    scan_status="CLEAN", scan_scanned_at=None, scan_engine="", scan_detail=""
                )
                instance.scan_status = "CLEAN"
                instance.scan_scanned_at = None
                instance.scan_engine = ""
                instance.scan_detail = ""
        if hasattr(instance, f"_previous_{field_name}_name"):
            delattr(instance, f"_previous_{field_name}_name")

    def delete_removed_file(sender, instance, **kwargs):
        current_file = getattr(instance, field_name, None)
        current_name = getattr(current_file, "name", "") or ""
        if current_name:
            transaction.on_commit(lambda name=current_name: delete_if_unreferenced(name))

    pre_save.connect(
        remember_previous_file,
        sender=model,
        weak=False,
        dispatch_uid=f"{dispatch_uid}.remember",
    )
    post_save.connect(
        delete_replaced_file,
        sender=model,
        weak=False,
        dispatch_uid=f"{dispatch_uid}.replace",
    )
    post_delete.connect(
        delete_removed_file,
        sender=model,
        weak=False,
        dispatch_uid=f"{dispatch_uid}.delete",
    )
