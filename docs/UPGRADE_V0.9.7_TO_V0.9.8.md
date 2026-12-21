# Upgrade v0.9.7 → v0.9.8

## O'zgarishlar

- Bitta additive API migration: `api.0002_operational_alert`.
- Yangi management commands: `backup_edutrack`, `verify_edutrack_backup`, `restore_edutrack_backup`, `check_operations`.
- Admin-only operations API va liveness probe qo'shildi.
- JSON structured stdout logs yoqildi.
- Docker Compose `edutrack_backups` volume qo'shadi.
- Yangi monitoring/backup environment sozlamalari `.env.example` hamda `.env.production.example` ga qo'shildi.

## Upgrade tartibi

1. `.env`, database, `media/` va v0.9.7 rollback nusxasini saqlang.
2. Ilova fayllarini v0.9.8 ga yangilang; `.env`, `db.sqlite3`, `media/` hamda yaratilgan lockfile'larni ustidan yozmang.
3. Python dependency'lari o'zgarmagan; yangi Python package talab qilinmaydi.
4. `py -3 manage.py migrate` ni bajaring.
5. `py -3 manage.py check` va `py -3 manage.py check_operations --dry-run` ni bajaring.
6. `py -3 manage.py backup_edutrack` orqali backup oling, keyin `verify_edutrack_backup` bilan checksum va arxiv tuzilmasini tekshiring.
7. Production alert email uchun `OPS_ALERT_EMAIL_ENABLED=True`, `OPS_ALERT_EMAILS=ops@example.org` va cooldown/disk/backlog chegaralarini sozlang.
8. Windows Task Scheduler yoki cron orqali `check_operations --fail-on-issues` ni muntazam ishlating. Backup komandasi uchun ham kundalik/haftalik jadval o'rnating; backup arxivlarini off-host, encrypted storage'ga ko'chiring. Eski nusxalarni faqat dry-run ro'yxatini ko'rib chiqqandan keyin `prune_edutrack_backups --execute` bilan tozalang.
9. Restore faqat oldindan to'xtatilgan ilova va workerlar bilan staging muhitida mashq qilinadi. `EDUTRACK_ALLOW_RESTORE=True` va `--confirm-restore` majburiy; media almashtirish uchun qo'shimcha `--restore-media` talab qilinadi.

## Database migration

`api.0002_operational_alert` faqat monitoring alert holati uchun bitta jadval yaratadi. Mavjud audit yozuvlari, foydalanuvchilar, o'quv ma'lumotlari va uploadlar o'zgartirilmaydi.

## Muhim

DB va media backup bir vaqtda atomik snapshot emas. Konsistent DB/media juftligi kerak bo'lsa backup oynasida upload va yozishlarni maintenance rejimida to'xtating. Backup fayllari maxfiy ma'lumotlarni o'z ichiga olishi mumkin; checksum encryption o'rnini bosa olmaydi.
