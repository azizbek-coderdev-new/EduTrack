# EduTrack Phase 18 — Backup, restore va operatsion monitoring

## v0.9.8 da bajarilgan ishlar

### Backup va tiklash

- `backup_edutrack` SQLite uchun SQLite Online Backup API, PostgreSQL uchun `pg_dump` custom formatidan foydalanadi.
- Media fayllar alohida ichki `tar.gz` arxivga yoziladi. Default backup paketi database, media va `manifest.json` ni bitta tashqi `tar.gz` ichiga yig'adi.
- Manifest ilova versiyasi, UTC vaqti, database turi, fayl hajmi va SHA-256 checksumlarni saqlaydi. Database nomi ko'rsatiladi, lekin ulanish parollari yoki server hostlari kiritilmaydi.
- Backup papkasi yangi yaratilganda POSIX tizimlarida `0700`, backup fayli `0600` ruxsat bilan yaratiladi. Windows ACL meros qilib olinadi; alohida cheklangan papkadan foydalaning.
- `verify_edutrack_backup` tashqi arxiv, checksum, media ichki arxivi, path traversal, symlink va maxsus fayllarni tekshiradi. Manifestdan tashqari qo'shimcha arxiv a'zolari rad etiladi; backup hajmi va fayl soni limitlanadi.
- `restore_edutrack_backup` faqat `--confirm-restore` hamda `EDUTRACK_ALLOW_RESTORE=True` bilan ishlaydi. Media tiklash qo'shimcha `--restore-media` flagini talab qiladi.
- SQLite restore oldidan rollback nusxasi olinadi. PostgreSQL restore oldidan `pg_dump` yordamida target DB snapshot olinadi; `pg_restore` xato bilan tugasa snapshot avtomatik qayta tiklanadi. Media restore yangi staging katalogiga chiqarilib, so'ng eski katalog nomi saqlangan holda atomik almashtiriladi. Media almashtirish muvaffaqiyatsiz bo'lsa, database ham oldingi snapshot holatiga qaytariladi.
- Restore komandasi oldidan dastur worker/processlarini to'xtatish shart. DB va media turli bosqichda backup qilinadi; qat'iy bir xil vaqt nuqtasi kerak bo'lsa, backup oynasida yozishlar/uploadlarni vaqtincha to'xtating.

### Monitoring va ogohlantirishlar

- `/api/v1/health/live/` — DB ga murojaat qilmaydigan liveness probe.
- `/api/v1/health/` — mavjud readiness probe; DB aloqasini tekshiradi.
- `/api/v1/admin/operations/` — faqat ADMIN roli uchun xizmatlar, disk sig'imi, fayl karantini, ClamAV va 24 soatlik mutatsion API audit statistikasi.
- React Control Room ichiga **Tizim holati** bo'limi qo'shildi.
- JSON stdout logging request ID, status code va duration_ms beradi. Query stringlar, IP manzillar, request body va credentiallar logga qo'shilmaydi. Ochiq ko'rinishi mumkin bo'lgan password/token qiymatlari formatterda maskalanadi.
- `check_operations` DB, ClamAV, media writable holati, disk bo'sh joyi, eski karantin backlog va auditga yozilgan mutatsion 5xx ulushini tekshiradi.
- `OperationalAlert` modeli ogohlantirishning first/last seen, ketma-ket takrorlanish va email cooldown holatini saqlaydi. Alertlar avtomatik resolve qilinadi.
- SMTP alertlar default o'chirilgan. Yuborish uchun `OPS_ALERT_EMAIL_ENABLED=True` va `OPS_ALERT_EMAILS` ni sozlang. Email yuborish xatolari JSON logga tushadi.
- Docker Compose uchun `/app/backups` persistent volume qo'shildi; Docker image build jarayonida papka `edutrack` service user'iga tegishli qilib yaratiladi.
- Monitoring backup volume'ning writable holati, bo'sh disk hajmi va eng so'nggi backup yoshini tekshiradi; yo'q yoki eskirgan nusxa uchun alert ochadi.
- `prune_edutrack_backups` 30 kun/30 nusxa default retention siyosatini qo'llaydi. Buyruq default holatda faqat dry-run; haqiqiy o'chirish uchun `--execute` aniq berilishi kerak. `--keep-last` doimo eng yangi nusxalarni saqlaydi.

## Buyruqlar

```powershell
# Backup yaratish
py -3 manage.py backup_edutrack

# Faqat DB backup, media kiritilmaydi
py -3 manage.py backup_edutrack --no-media

# Arxivni checksum va path-safety bo'yicha tekshirish
py -3 manage.py verify_edutrack_backup backups\edutrack-backup-YYYYMMDDTHHMMSSZ.tar.gz

# Dry-run monitoring: alert saqlamaydi va email yubormaydi
py -3 manage.py check_operations --dry-run

# Eski backup'larni ko'rib chiqish; dry-run default
py -3 manage.py prune_edutrack_backups

# Faqat ro'yxatni tekshirgandan keyin o'chirish
py -3 manage.py prune_edutrack_backups --execute

# Scheduled monitoring: muammo bo'lsa non-zero exit
py -3 manage.py check_operations --fail-on-issues

# RESTORE — oldin app workerlarini to'xtating, alohida tasdiqlang
$env:EDUTRACK_ALLOW_RESTORE = "True"
py -3 manage.py restore_edutrack_backup backups\edutrack-backup-YYYYMMDDTHHMMSSZ.tar.gz --confirm-restore --restore-media
```

Linux/Docker misoli:

```bash
docker compose exec -T web python manage.py backup_edutrack
docker compose exec -T web python manage.py check_operations --fail-on-issues
```

Backup restore qilinadigan hostdagi fayl yo'li web konteyneriga mount qilinishi yoki arxiv avval konteynerga xavfsiz ko'chirilishi kerak. Restore paytida web, task worker va cron jarayonlari to'xtatilgan bo'lishi shart.

## Security / operational cheklovlar

- Backup arxivlari ta'lim yozuvlari va shaxsiy ma'lumotlarni o'z ichiga olishi mumkin. Ularni oddiy public papka, Git yoki web static/media yo'liga joylamang. Local disk ruxsatlarini cheklang va off-host nusxalarni alohida encryption bilan saqlang.
- Backup checksumlar arxiv buzilishini aniqlaydi; ular maxfiylik yoki manba autentifikatsiyasini ta'minlamaydi.
- Restore — destructive operation. Avval `verify_edutrack_backup` bajaring, servisni to'xtating, `EDUTRACK_ALLOW_RESTORE=True` ni faqat restore sessiyasi uchun yoqing va restore'dan keyin staging tekshiruvini bajaring.
- PostgreSQL restore'da target database ichidagi schema obyektlari `pg_restore --clean --if-exists` bilan almashtiriladi. Avtomatik rollback dump ham hosil qilinadi.
- `check_operations` audit statistikasi faqat `AuditEvent` ga yoziladigan mutatsion API so'rovlarini qamrab oladi; barcha HTTP GET/POST so'rovlarining universal error-rate metri emas.
- Backup retention faqat qat'iy nom formatidagi `edutrack-backup-*.tar.gz` arxivlarini ko'radi; PostgreSQL `pre-restore` rollback dump'larini yoki boshqa fayllarni avtomatik o'chirmaydi.
- Monitoring command DB ishlamasa OperationalAlert yozolmaydi; `--fail-on-issues` exit code scheduler/monitoring tizimi tomonidan kuzatilishi kerak.
- Runtime Windows QA, PostgreSQL/SMTP/ClamAV/Docker integration va haqiqiy restore rehearsal v1.0.0 final gate uchun qoldirilgan.
