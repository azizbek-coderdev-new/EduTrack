# EduTrack — ta'lim boshqaruv platformasi

EduTrack — o'quvchi, o'qituvchi va administrator uchun mo'ljallangan full-stack ta'lim boshqaruv tizimi. Platforma React 19.3 frontend, Django 5.2 LTS JSON API backend va PostgreSQL ma'lumotlar bazasi asosida ishlab chiqiladi. Joriy source versiya: **v1.0.0-rc1** (release candidate; production uchun tasdiqlanmagan). v0.9.3 audit tarixi, request ID va API query optimizatsiyasini; v0.9.4 audit retention va batch cleanup vositasini; v0.9.5 SQL analytics agregatsiyasi, API cache privacy, pagination va upload tekshiruvlarini qo‘shdi. v0.9.6 dependency integrity va takrorlanuvchi build jarayonini yaxshilagan. v0.9.7 esa barcha o‘quv uploadlariga ClamAV asosidagi karantin, fail-closed download gate, admin qayta skanerlash va Docker ichki antivirus servisni qo‘shdi. v0.9.8 SQLite/PostgreSQL backup va tekshiriladigan restore, JSON structured logging, backup freshness/retention nazorati, operatsion monitoring/SMTP alertlari hamda admin tizim holati panelini qo‘shadi. v0.9.9 administrator CRUD, server-side qidiruv/sahifalash, read-only data-retention inventari va ixtiyoriy Playwright staging smoke-testlarini qo‘shadi. Windows runtime testlarini v1.0.0 funksiyalari tugagach bajarish kelishuvimiz saqlanadi; v0.9.9 runtime testlari bajarilgan deb ko‘rsatilmaydi.

## Arxitektura

- **Frontend:** React 19.3 + Vite 8.4 + JavaScript + Lucide React 1.93 (source v1.0.0-rc1).
- **Backend:** Python 3.11–3.14 va Django 5.2.20 LTS.
- **API:** Django JSON endpoints (`/api/v1/`), session authentication va CSRF himoyasi.
- **Database:** SQLite (lokal ishlab chiqish va testlar) yoki PostgreSQL (production uchun majburiy).
- **Build:** Vite production build, Django static files / WhiteNoise.

React — foydalanuvchi interfeysi; Django esa autentifikatsiya, rollar, ruxsatlar, biznes logika va ma'lumotlar bilan ishlaydi. Ular HTTP JSON API orqali bog'langan. React rasmiy qo'llanmasi: https://react.dev/learn. Vite qo'llanmasi: https://vite.dev/guide/. React 19.3, Vite 8.4 va @vitejs/plugin-react 6.3 versiyalari 2026-12-16 holatidagi rasmiy reliz ma'lumotlariga mos tanlangan. Django 5.2.20 LTS Python 3.11–3.14 bilan mos (Python 3.14 Django 5.2.8 dan qo'llanadi) va uzoqroq qo'llab-quvvatlash uchun tanlandi.

## 1. Kerakli dasturlar

- Python 3.11–3.14 (tavsiya: Python 3.14).
- Node.js 22.12+ va npm (Vite 8 uchun talab).
- PostgreSQL (ixtiyoriy; lokal boshlash uchun SQLite yetarli).

## 2. Backend o'rnatish — Windows PowerShell

Terminal 1 (virtual muhitni faollashtirish shart emas):

```powershell
cd edutrack
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py seed_demo
.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```

`.env.example` da ClamAV local development uchun o‘chiq. Bunday holatda yangi yuklangan fayllar `PENDING` karantinda qoladi va yuklab olinmaydi. Fayl almashish oqimini lokal sinash uchun ClamAV servisni ishga tushirib, `.env` ichida `CLAMAV_ENABLED=True` va `CLAMAV_HOST=127.0.0.1` ni sozlang. Production sozlamalari uchun `.env.production.example` va `docs/PHASE_17.md` ga qarang.

Lokal muhitda `requirements.lock.txt` dan foydalaning: unda Python paketlarining versiyalari exact pinlangan. Agar `requirements-hashed.lock.txt` yaratilgan va repoga qo‘shilgan bo‘lsa, `py -3 -m pip install --require-hashes -r requirements-hashed.lock.txt` ishlating. `py -3 -m pip install -r requirements.lock.txt` va `py -3 manage.py ...` buyruqlari Windows Microsoft Store alias muammosini chetlab o‘tadi. `python` buyrug'i Microsoft Store alias'iga yo'naltirilgan Windows tizimlarida `py -3` launcher'ini ishlating.

## 3. Frontend o'rnatish — Windows PowerShell

Terminal 2:

```powershell
cd edutrack\frontend
if (Test-Path package-lock.json) { npm ci } else { npm install }
npm run dev
```

Brauzerda **http://127.0.0.1:5173** manzilini oching. Vite `/api`, `/academics` va `/assignments` so'rovlarini Django backendiga yo'naltiradi.

## 4. Linux / macOS

Backend:

```bash
cd edutrack
python3 -m venv .venv
source .venv/bin/activate
cp .env.example .env
python -m pip install -r requirements.lock.txt
python manage.py migrate
python manage.py seed_demo
python manage.py runserver 127.0.0.1:8000
```

Frontend (boshqa terminalda):

```bash
cd edutrack/frontend
if [ -f package-lock.json ]; then npm ci; else npm install; fi
npm run dev
```

## 5. Demo foydalanuvchilar

`python manage.py seed_demo` lokal namoyish uchun quyidagi hisoblarni yaratadi:

| Rol | Username | Password |
|---|---|---|
| Administrator | `admin-demo` | `AdminDemo2026!` |
| O'qituvchi | `teacher-demo` | `TeacherDemo2026!` |
| O'quvchi | `student-demo` | `StudentDemo2026!` |

Bu ma'lumotlar faqat lokal demo uchun. Ommaviy serverga joylashdan oldin demo hisoblarni o'chiring yoki parollarini almashtiring.

## 6. React production build

```bash
cd frontend
if [ -f package-lock.json ]; then npm ci; else npm install; fi
npm run build
cd ..
python manage.py collectstatic --noinput
python manage.py runserver
```

Build `static/react-build/` ichiga yoziladi. WhiteNoise statik fayllarni siqadi; Vite fayllari o‘zining hash nomlarini saqlab qoladi. Django bosh sahifasi build mavjud bo'lsa React SPA'ni beradi; build bo'lmasa eski Django landing sahifasi fallback sifatida qoladi. Production'da WhiteNoise yoki Nginx `/static/` fayllarini tarqatishi kerak.

## 7. Asosiy API endpointlar

| Endpoint | Vazifa |
|---|---|
| `GET /api/v1/health/` | Database readiness tekshiruvi (maxfiy ma'lumot qaytarmaydi) |
| `GET /api/v1/auth/csrf/` | CSRF token olish |
| `GET /api/v1/auth/me/` | Joriy foydalanuvchi |
| `POST /api/v1/auth/login/` | Tizimga kirish |
| `POST /api/v1/auth/register/` | O'quvchi sifatida ro'yxatdan o'tish |
| `POST /api/v1/auth/logout/` | Tizimdan chiqish |
| `GET /api/v1/dashboard/` | Rolga mos statistik dashboard |
| `GET /api/v1/analytics/` | Administrator analitikasi (faqat admin) |
| `GET /api/v1/admin/audit-events/?page=1&page_size=25` | O‘zgartirishlar tarixi, sahifalangan (faqat admin) |
| `GET, PATCH /api/v1/profile/` | Joriy foydalanuvchi profilini ko'rish/tahrirlash |
| `POST /api/v1/profile/password/` | Joriy parol bilan parolni almashtirish |
| `POST /api/v1/auth/password-reset/` | Email orqali parol tiklash havolasini yuborish |
| `POST /api/v1/auth/password-reset/confirm/` | Token orqali yangi parol o'rnatish |
| `GET /api/v1/courses/` | Fanlar / guruh biriktiruvlari |
| `GET, POST /api/v1/assignments/` | Topshiriqlar ro'yxati / yaratish |
| `POST /api/v1/assignments/{id}/submit/` | O'quvchi javobini topshirish |
| `GET /api/v1/teacher/submissions/` | O'qituvchi uchun yuborilgan ishlar |
| `POST /api/v1/submissions/{id}/grade/` | Ishni baholash |
| `GET /api/v1/grades/` | O'quvchining baholari |
| `GET /api/v1/schedule/` | Rolga mos dars jadvali |
| `GET /api/v1/admin/schedule/` | Admin uchun barcha darslar jadvali |
| `POST /api/v1/admin/schedule/create/` | Dars qo'shish va vaqt to'qnashuvini tekshirish |
| `GET, POST /api/v1/materials/` | O'quv materiallarini ko'rish / yuklash |
| `GET, POST /api/v1/announcements/` | E'lonlarni ko'rish / yaratish |
| `GET, POST /api/v1/attendance/` | Davomat tarixi / davomat belgilash |
| `GET /api/v1/notifications/` | Foydalanuvchining bildirishnomalari |
| `POST /api/v1/notifications/{id}/read/` | Bitta bildirishnomani o'qilgan qilish |
| `POST /api/v1/notifications/read-all/` | Barcha bildirishnomalarni o'qilgan qilish |
| `GET /api/v1/reports/export/?kind=grades` | Baholarni CSV eksport qilish |
| `GET /api/v1/reports/export/?kind=attendance` | Davomatni CSV eksport qilish |
| `GET /api/v1/reports/export/?kind=users` | Foydalanuvchilarni CSV eksport qilish (faqat admin) |
| `GET /api/v1/reports/pdf/?kind=attendance` | Rolga mos davomat PDF hisoboti |
| `GET /api/v1/reports/pdf/?kind=grades` | Rolga mos baholar PDF hisoboti |
| `GET /api/v1/reports/pdf/?kind=overview` | Umumiy PDF hisobot (faqat admin) |
| `PATCH /api/v1/admin/users/{id}/update/` | Foydalanuvchi profil/rol/aktiv holatini yangilash |
| `/api/v1/admin/...` | Foydalanuvchi, guruh, fan, dars biriktiruvi va jadvalni boshqarish |

Unsafe HTTP metodlarida Django CSRF himoyasi ishlaydi. Login Django session cookie orqali yuritiladi. React va Django frontend dev serverida Vite proxy orqali bir origin sifatida ishlaydi.

## 8. Django testlari va tekshiruvlar

Windows'da tavsiya etilgan development release tekshiruvi: `cmd /c scripts\release-check.cmd`. v1.0.0 final gate uchun lockfile'lar yaratilgach `cmd /c scripts\release-check-final.cmd` bajaring. Bu oddiy Windows batch skript bo'lib, PowerShell ExecutionPolicy'ni o'zgartirishni talab qilmaydi. PowerShell skripti ham mavjud: `.\scripts\release-check.ps1` (tashkilot siyosati ruxsat bersa). Linux/macOS'da `./scripts/release-check.sh` bajaring. Windows skript avval `.venv\Scripts\python.exe`, keyin `py -3`, so'ng `python` interpreterini qidiradi.

```bash
python manage.py check
python manage.py test
python manage.py makemigrations --check --dry-run
```

Repositoryda 153 ta Django test metodi mavjud (manba koddagi test inventory): autentifikatsiya, role permission, data-integrity, upload validation, malware scanning, audit trail, production konfiguratsiyasi va boshqa regressiya testlari. v0.9.2 uchun foydalanuvchi Windows muhitida 93/93 test, React build va static collection muvaffaqiyatli bajarilgan. v0.9.9 ning 153 ta Django test metodi source’da mavjud; v1.0.0-rc1 uchun ham ular runtime’da qayta bajarilishi shart. API testlari autentifikatsiya, CSRF bilan login, o‘quvchi topshiriq topshirishi, role permission, o‘qituvchi baholash va fayl mazmunini tekshirish jarayonlarini qamrab oladi. 7-bosqich readiness endpoint, noto'g'ri JSON shakllari va email takrorlanishini tekshiradi.

5-bosqich testlari davomat belgilash, foydalanuvchi boshqaruvi, bildirishnoma maxfiyligi va CSV hisobotlarini qamrab oladi. 8-bosqich testlari noto‘g‘ri JSON payload, uzun e’lon sarlavhasi, rang validatsiyasi, NaN baho va maksimal ball chegarasini qamrab oladi. 6-bosqich testlari profil, parolni tiklash, analitika ruxsatlari va PDF eksportlarini tekshiradi. Batafsil: `docs/PHASE_5.md`, `docs/PHASE_6.md`.

## 9. Email va parolni tiklash

Local development rejimida `EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend` ishlatiladi. Parolni tiklash so'rovi bajarilganda xat Django backend terminalida ko'rinadi. Vite orqali ishlayotganingizda `.env` ichidagi `FRONTEND_BASE_URL=http://127.0.0.1:5173` bo'lishi kerak.

Production'da SMTP sozlang:

```env
FRONTEND_BASE_URL=https://your-domain.example
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
EMAIL_HOST=smtp.your-provider.example
EMAIL_PORT=587
EMAIL_HOST_USER=your-smtp-user
EMAIL_HOST_PASSWORD=your-smtp-password
EMAIL_USE_TLS=True
EMAIL_USE_SSL=False
DEFAULT_FROM_EMAIL=EduTrack <noreply@your-domain.example>
PASSWORD_RESET_TIMEOUT=3600
```

Havola bir soat (3600 sekund) amal qiladi. SMTP parolini GitHub'ga joylamang; faqat serverdagi `.env` yoki secret manager'da saqlang.

## 10. Docker orqali production ishga tushirish

Production uchun `.env.production.example` faylidan `.env` yarating. Oddiy `.env.example` faqat lokal development uchun. `.env.production.example` ichidagi barcha placeholder qiymatlarni almashtiring. `SECRET_KEY` va `DB_PASSWORD` qiymatlarini o'zgartiring (kalit yaratish: `python -c "import secrets; print(secrets.token_urlsafe(64))"`); `ALLOWED_HOSTS` va `FRONTEND_BASE_URL` ni deploy domeningizga moslang. Production uchun SMTP parametrlarini ham to'ldiring.

```bash
docker compose up --build -d
docker compose logs -f web
```

Compose PostgreSQL'ni ishga tushiradi, React frontend'ni Docker build ichida yig'adi, Django production check, migration va `collectstatic` bosqichlarini bajarib, Gunicorn bilan servisni ochadi. Django konteyneri root bo'lmagan `edutrack` foydalanuvchisi sifatida ishlaydi. TLS reverse proxy (masalan, Nginx yoki hosting platformasi) oldida ishlatish tavsiya etiladi. Reverse proxy `X-Forwarded-Proto: https` headerini uzatishi kerak. `SECURE_SSL_REDIRECT=True` ni HTTPS proxy sozlangandan keyingina yoqing.

Production sozlamalari xavfsiz bo'lmasa, ilova ishga tushishni rad etadi. Talablar ro'yxati: `docs/PRODUCTION_SECURITY.md`; to'liq operatsion ko'rsatmalar: `docs/PRODUCTION_RUNBOOK.md`.

## 11. PostgreSQL

`.env` ichida quyidagi parametrlarni sozlang:

```env
DB_ENGINE=postgresql
DB_NAME=edutrack
DB_USER=edutrack
DB_PASSWORD=replace-this-with-a-generated-secret
DB_HOST=127.0.0.1
DB_PORT=5432
```

So'ng `python manage.py migrate` bajaring.

## 11A. v0.9.0–v0.9.2 Production hardening and security audit

- Production settings startup vaqtida kuchli `SECRET_KEY` va `DB_PASSWORD`, PostgreSQL, aniq public `ALLOWED_HOSTS`, HTTPS frontend URL, SMTP, TLS redirect, bir yillik HSTS, reverse-proxy header hamda Secure cookie sozlamalarini talab qiladi.
- `.env.example` faqat development uchun; production deploy `.env.production.example` dan boshlanadi.
- Docker ilovasi root bo'lmagan `edutrack` foydalanuvchisi sifatida ishlaydi.
- Docker health-check HTTPS reverse proxy ortidagi `X-Forwarded-Proto` holatini hisobga oladi.
- CI `manage.py check --deploy` ni production-simulyatsiya konfiguratsiyasi bilan ishga tushiradi.
- Backup, restore, rollback va deploy tekshiruvlari `docs/PRODUCTION_RUNBOOK.md` da berilgan.

## 11B. v0.9.2 upload validation and maintainability

- Yuklangan fayllar uchun kengaytma va 10 MB limitdan tashqari basic file-signature tekshiruvi qo‘shildi. PDF, PNG, JPEG, OLE DOC/PPT va ZIP paketlari uchun tarkib tekshiriladi; DOCX/PPTX uchun kutilgan Open XML arxiv yozuvlari talab qilinadi.
- Bo‘sh fayllar, NUL baytli matn fayllari, noto‘g‘ri nomlangan yoki buzilgan arxivlar rad etiladi.
- Fayl tekshiruvi `Content-Type` header'iga ishonmaydi; bu header mijoz tomonidan berilishi mumkin.
- Yangi regressiya testlari kengaytma/content mismatch, yaroqsiz ZIP, noto‘g‘ri Office arxivi, bo‘sh fayl va limitdan katta yuklashlarni qamrab oladi.
- Bu signature validation antivirus skaneri yoki kontentni xavfsizlantirish (CDR) o‘rnini bosmaydi. Ommaviy deployment uchun quarantine/scanning service keyingi bosqich sifatida tavsiya etiladi.


## 11C. v0.9.3–v0.9.5 audit, performance and data lifecycle

- Har bir HTTP javobida `X-Request-ID` qaytariladi; support/debug jarayonida shu identifikator orqali so‘rovni bog‘lash mumkin.
- API orqali `POST`, `PUT`, `PATCH` va `DELETE` so‘rovlari uchun audit metama’lumoti saqlanadi. Body, parol, token, cookie, IP manzil va query string saqlanmaydi. Autentifikatsiya endpointlari audit feed’dan chiqarilgan.
- Administrator `Faoliyat tarixi` sahifasida yozuvlarni ko‘radi, qidiradi va sahifalaydi; boshqa rollar endpointga kira olmaydi.
- O‘quvchi topshiriqlari filtered prefetch orqali, administrator guruh hisoblari aggregate query orqali olinadi.
- Audit yozuvlari standart 180 kun saqlanadi. `AUDIT_LOG_RETENTION_DAYS` qiymati 30–3650 kun oralig‘ida sozlanadi.
- Avval `py -3 manage.py prune_audit_events --dry-run` bilan ko‘riladi, keyin `py -3 manage.py prune_audit_events` batch’larda tozalaydi. Windows Task Scheduler yoki cron orqali kundalik/haftalik ishga tushirish tavsiya etiladi.
- Audit saqlash best-effort: yozuvni bazaga saqlash xatolari server loglariga yoziladi. Audit jadvalini shifrlangan backup’ga qo‘shing va kirishni cheklang.


## 11D. v0.9.5 analytics, API privacy and upload validation

- `/api/v1/` javoblari `Cache-Control: private, no-store`, `Pragma: no-cache` va `Vary: Cookie` sarlavhalari bilan qaytariladi.
- Admin analytics olti oylik davomat, baholash va yangi foydalanuvchi statistikalarini guruhlangan DB query’lari orqali oladi. Barcha baholar Python xotirasiga ko‘chirilmaydi; o‘rtacha va interval bucket’lari SQL agregatsiyasida hisoblanadi.
- Student davomat tarixi va bildirishnomalar sahifalanadi; mavjud API mijozlari uchun pagination parametrlari yuborilmaganda eski response shakli saqlanadi.
- React sahifa so‘rovlarida request sequence himoyasi mavjud: avvalgi qidiruvning kechikib kelgan javobi yangi natijani bosib ketmaydi.
- PNG/JPEG fayllar format imzosi va Pillow strukturaviy tekshiruvidan o‘tadi; UTF-16/UTF-32 matn fayllari BOM orqali aniqlanadi. Bu antivirus yoki malware quarantine o‘rnini bosmaydi.
- `cleanup_auth_rate_limits` eski throttle yozuvlarini `--batch-size` orqali kichik tranzaksiyalarda tozalaydi; `--dry-run` o‘chirmasdan hisoblaydi.
- Release-check Python dependency konfliktlarini `pip check` bilan tekshiradi; CI migration, maintenance dry-run va static collection bosqichlarini ham bajaradi.


## 12. Tuzilma

```text
edutrack/
├── accounts/             # User modeli, rollar va auth throttling
├── academics/            # Guruhlar, fanlar, jadval, materiallar, davomat
├── assignments/          # Topshiriqlar, submission va baholash
├── dashboard/            # Server-rendered fallback sahifalari
├── api/                  # JSON API, upload tekshiruvi va API testlari
├── config/               # Django sozlamalari, production validator, URL'lar
├── frontend/             # React + Vite ilovasi
│   ├── src/
│   ├── index.html
│   ├── package.json
│   └── vite.config.js
├── static/                # CSS/JS va React production build
├── templates/             # Server-rendered fallback shablonlari
├── docs/                  # Arxitektura, deploy, test va release hujjatlari
├── scripts/               # Windows/Linux release-check skriptlari
├── .github/workflows/     # CI pipeline
├── requirements.txt
├── requirements.lock.txt
├── CHANGELOG.md
├── SECURITY.md
└── manage.py
```

## 13. Hozirgi funksional qamrov

- Uchta rol: Student, Teacher, Admin.
- React login/register va rolga mos SPA dashboard.
- Fanlar va guruhlar ro'yxati.
- Topshiriq yaratish, fayl yoki matn bilan topshirish.
- O'qituvchi ishlarni baholashi va izoh qoldirishi.
- O'quvchi baholarini ko'rishi.
- Dars jadvali va materiallar.
- E'lonlar.
- Admin foydalanuvchilar, guruhlar, fanlar, dars biriktiruvlari va dars jadvalini boshqarishi.
- Fayllar uchun mavjud himoyalangan Django download route'lari.
- Davomat: o'qituvchi faqat o'z guruhida qayd kiritadi; o'quvchi faqat o'z tarixini ko'radi.
- Admin analitikasi: 6 oylik faollik, davomat holatlari, baholar taqsimoti va guruhlar ko'rsatkichlari.
- PDF hisobotlar: baholar, davomat va administrator uchun umumiy ko'rsatkichlar.
- Profil sozlamalari: shaxsiy ma'lumotlarni yangilash va joriy parol orqali parolni almashtirish.
- Parolni tiklash: tokenli, muddati cheklangan email havolasi; mavjud bo'lmagan email manzillar uchun ham bir xil javob qaytariladi.
- Bildirishnomalar: yangi topshiriq, baho, e'lon va davomat hodisalari bo'yicha xabarlar.
- Foydalanuvchini tahrirlash va hisobni faolsizlantirish/faollashtirish.
- Baholar, davomat va foydalanuvchilar uchun rolga mos CSV hisobotlar.

Keyingi iteratsiyalarda malware scanning/quarantine, kengaytirilgan monitoring va PostgreSQL/SMTP/Docker deployment sinovlari kuchaytiriladi.

## Dependency lockfiles va supply-chain himoyasi

Barcha to‘g‘ridan-to‘g‘ri Python va npm dependency versiyalari exact pinlangan. Network mavjud muhitda haqiqiy lockfile yaratish uchun:

```powershell
cmd /c scripts\bootstrap-lockfiles.cmd
```

Bu `frontend/package-lock.json` ni yaratadi, `npm ci` bilan tekshiradi, `npm audit` bajaradi va `requirements-hashed.lock.txt` ni pip-tools yordamida SHA-256 hashlar bilan yaratadi. Lockfile'larni qo‘lda tahrirlamang. Batafsil: `docs/DEPENDENCY_MANAGEMENT.md`.

Oddiy offline policy tekshiruvi `python scripts/check_dependency_policy.py`; final release oldidan qat'iy rejim `python scripts/check_dependency_policy.py --strict` bo‘lishi kerak. `scripts/release-check-final.cmd` shu strict gate, pip-audit va npm audit'ni ham bajaradi.

## 14. CI, health-check va xavfsizlik

GitHub Actions workflow `.github/workflows/ci.yml` push/pull request va haftalik schedule bo‘yicha backend testlari, Python dependency audit, React build, npm audit, static collection, production checks va Docker Compose konfiguratsiyasini tekshiradi. `.github/dependabot.yml` pip, npm, Docker va GitHub Actions yangilanishlarini haftalik kuzatadi. Docker Compose web health-check uchun `GET /api/v1/health/` endpointidan foydalanadi. Endpoint database ulanishini sinaydi va ichki xatolik tafsilotlarini tashqariga chiqarmaydi.

`SECURITY.md` ichida zaifliklarni xabar qilish hamda production xavfsizlik ro'yxati berilgan. Dependency boshqaruvi va lockfile jarayoni `docs/DEPENDENCY_MANAGEMENT.md` hujjatida; v1.0 gacha bo‘lgan release talablari `docs/FINAL_RELEASE_GATE.md` hujjatida keltirilgan. Mobil menyu va navigatsiyaga accessibility atributlari, keyboard focus ko'rsatkichlari, skip-link va React render xatolari uchun fallback qo'shilgan.

## 15. Versiyalar va muhim eslatma — paketlarni o'rnatish

v0.9.2 foydalanuvchining Windows muhitida 93/93 Django testi, Vite production build, migration tekshiruvlari va static collection orqali tasdiqlangan. v0.9.9/v1.0.0-rc1 source tree'da 153 ta Django test metodi mavjud; ular Windows runtime'da v1.0.0 final release oldidan bajarilishi shart. Docker/SMTP/PostgreSQL production integratsiyasi alohida deployment muhitida tekshiriladi. `requirements.lock.txt` va `frontend/package.json` direct dependency versiyalarini exact pinlaydi. Ushbu build muhitida npm/PyPI registry DNS ishlamagani uchun haqiqiy `frontend/package-lock.json` va `requirements-hashed.lock.txt` yaratilmagan. Ularni tarmoqqa ulangan kompyuterda `scripts/bootstrap-lockfiles.cmd` yoki `scripts/bootstrap-lockfiles.sh` orqali yaratish, ko‘rib chiqish va repoga qo‘shish kerak. Hozir CI/Docker shu lockfile'lar yo‘q bo‘lsa warning chiqarib version-pinned fallback ishlatadi; bu to‘liq transitive reproducibility emas.


### Historical note: v0.8.0 release audit

Release auditida quyidagi tuzatishlar kiritildi: production muhitida DEBUG default o‘chiq; baholashda `NaN`/chekli bo‘lmagan Decimal qiymatlari rad etiladi; ball 2 kasr xonasi bilan tekshiriladi; `10000.00` ballni saqlash uchun Decimal maydoni kengaytirildi; CSV eksport javoblari `private, no-store` bilan belgilanadi; jadvalda guruh, o‘qituvchi va xona vaqti to‘qnashuvi tekshiriladi; guruh/fan yaratishda model validatsiyasi ishlatiladi; demo seed komandasi `DEBUG=False` muhitida bloklanadi; foydalanuvchi parollari va e’lon maydonlari uzunligi/formatiga API validatsiyasi kuchaytirildi.

Runtime tekshiruvlar faqat Django/npm paketlari o‘rnatilgandan keyin to‘liq bajariladi. Python compile, frontend JSX parse, YAML va arxiv yaxlitligi tekshiruv natijalari release audit hisobotida alohida qayd etiladi.


### Periodic authentication-throttle cleanup

Run the following command daily (for example, with Windows Task Scheduler or cron) to remove expired hashed throttle buckets:

```powershell
py -3 manage.py cleanup_auth_rate_limits
```

For production behind a reverse proxy, configure trusted client-IP forwarding at the proxy rather than accepting arbitrary `X-Forwarded-For` values from clients. Also apply edge rate limiting to the login and password-reset routes.


Yangilash bo‘yicha ko‘rsatma: v0.9.4 dan v0.9.5 ga o‘tishda `docs/UPGRADE_V0.9.4_TO_V0.9.5.md` yo‘riqnomasini bajaring. v0.9.5 quyidagi beshta additive indeks migration’ini qo‘llaydi: `accounts.0003_user_role_name_index`, `accounts.0004_user_joined_date_index`, `assignments.0004_assignment_submission_query_indexes`, `assignments.0005_submission_status_submitted_date_index` va `academics.0006_learning_query_indexes`. Ular jami 11 ta query indeksini qo‘shadi; o‘quv ma’lumotlarini o‘zgartirmaydi. Har doim `.env`, database va `media/` backup oling.

### v0.9.1–v0.9.2 security and integrity improvements

- Login attempts are limited by HMAC-keyed database buckets; raw IP addresses and identifiers are not stored in throttle records.
- Public registration and password-reset requests have per-source and per-identity rate limits.
- Non-empty email addresses have a case-insensitive database uniqueness constraint. Existing duplicates are detected before migration and require manual resolution rather than silent account changes.
- Teacher-facing submissions and attendance responses omit student email and phone fields; administrators retain contact access through user management.
- User role/superuser partial saves keep Django's `is_staff` flag synchronized.
- PostgreSQL uses connection health checks, bounded connect timeout and configurable `DB_SSLMODE`.
- Daily cleanup command: `py -3 manage.py cleanup_auth_rate_limits`.
- Python dependencies are version-pinned in `requirements.lock.txt` and used by Docker/CI (hash-based lock is not yet generated). A frontend `package-lock.json` could not be regenerated in the isolated authoring environment because npm registry DNS requests timed out; direct frontend dependency versions remain exact-pinned in `frontend/package.json`.




### v0.9.5 dan v0.9.6 ga yangilash

v0.9.6 application database schema'siga yangi migration qo‘shmaydi. `.env`, database va `media/` backupini saqlang, yangi fayllarni chiqarib, `requirements.lock.txt` ni o‘rnating. Lockfile bootstrap bajarilmagan bo‘lsa, frontend uchun `npm install` fallback ishlaydi. Barcha ko‘rsatmalar: `docs/UPGRADE_V0.9.5_TO_V0.9.6.md`.


### v0.9.6 dan v0.9.7 ga yangilash

v0.9.7 ikkita additive migration qo‘shadi. Barcha oldingi mavjud uploadlar `PENDING` karantin holatiga o‘tadi; ClamAV orqali qayta tekshirilmaguncha ularni yuklab olish bloklanadi. Production’da `CLAMAV_ENABLED=True`, `CLAMAV_HOST=clamav`, `CLAMAV_PORT=3310` va mos timeout sozlamalarini kiriting. Docker Compose ClamAV servisni private tarmoqda ishga tushiradi. Batafsil: `docs/UPGRADE_V0.9.6_TO_V0.9.7.md` va `docs/PHASE_17.md`.


### v1.0.0-rc1 release candidate

v1.0.0-rc1 yangi mahsulot funksiyalarini ko‘paytirish o‘rniga release hardening bosqichidir: source/ZIP artefakt tekshiruvchisi, Windows smoke CI, strict v1.0.0 tag workflow, admin operations va Student/Teacher admin-access denial uchun ixtiyoriy Playwright tekshiruvlari, release plan/sign-off/rollback hujjatlari qo‘shildi. Bu candidate yangi database migration yoki runtime dependency qo‘shmaydi.

**Muhim:** v1.0.0-rc1 production release emas. Django runtime testlari, Vite build, registry orqali haqiqiy lockfile yaratish, pip/npm security audit, Windows release-check, PostgreSQL/SMTP/ClamAV/Docker, to‘liq browser E2E, restore rehearsal va institutsional sign-off hali bajarilishi shart. Batafsil: `docs/V1.0_RELEASE_PLAN.md`, `docs/FINAL_RELEASE_GATE.md`, `docs/RELEASE_SIGNOFF_TEMPLATE.md`.

### v0.9.9 dan v1.0.0-rc1 ga yangilash

RC1 schema migration qo‘shmaydi. `.env`, database, `media/`, `backups/` va yaratilgan dependency lockfile'larni saqlang. Avval backup oling va tekshiring, so‘ng source fayllarini yangilang. `docs/UPGRADE_V0.9.9_TO_V1.0.0_RC1.md` ko‘rsatmalariga amal qiling.

### v0.9.7 dan v0.9.8 ga yangilash

v0.9.8 bitta additive migration (`api.0002_operational_alert`) qo‘shadi. Upgrade oldidan `.env`, database va `media/` backupini oling. Ilova fayllarini yangilang, so‘ng `py -3 manage.py migrate` bajaring. Backup, checksum tekshiruvi, restore xavfsizlik gate'lari va monitoring buyruqlari uchun `docs/UPGRADE_V0.9.7_TO_V0.9.8.md` hamda `docs/PHASE_18.md` ga qarang.

### Backup va monitoring

- Backup: `py -3 manage.py backup_edutrack`
- Tekshirish: `py -3 manage.py verify_edutrack_backup <backup.tar.gz>`
- Monitoring: `py -3 manage.py check_operations --dry-run`
- Scheduled monitoring: `py -3 manage.py check_operations --fail-on-issues`
- Restore faqat ilova/workerlar to‘xtatilganda, `EDUTRACK_ALLOW_RESTORE=True` va `--confirm-restore` bilan bajariladi. Media uchun qo‘shimcha `--restore-media` talab qilinadi.

Backup checksumlari shifrlash o‘rnini bosmaydi. Arxivlarda ta’lim ma’lumotlari bo‘lishi mumkin; ularni cheklangan papkada saqlang va off-host nusxalarni alohida shifrlang.


### v0.9.8 dan v0.9.9 ga yangilash

v0.9.9 schema migration qo‘shmaydi. `.env`, database va `media/` backupini oling, v0.9.9 arxivini ilova fayllari ustiga chiqaring. Administrator CRUD va search/pagination API yo‘llari `docs/PHASE_19.md` da berilgan. Guruhlarni arxivlash akademik yozuvlarni saqlaydi; fan/dars biriktiruvini o‘chirish tarix bilan bog‘langan bo‘lsa bloklanadi.

### Data retention va E2E

`py -3 manage.py audit_data_retention` faqat eski yozuvlar bo‘yicha inventar chiqaradi, hech qanday yozuvni o‘chirmaydi. Muassasaning rasmiy saqlash jadvali uchun `docs/DATA_RETENTION_POLICY.md` ni ko‘rib chiqing. Browser smoke testlari staging muhitda `requirements-e2e.txt` va `docs/PHASE_19.md` ko‘rsatmalari bilan ishga tushiriladi; production bazada bajarmang.
