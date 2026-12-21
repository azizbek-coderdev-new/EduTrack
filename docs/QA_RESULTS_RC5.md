# EduTrack v0.8.0-rc5 — Windows QA natijalari

## Tekshiruv manbasi

Natijalar foydalanuvchi tomonidan Windows PowerShell terminalida bajarilgan real `cmd /c scripts/release-check.cmd` chiqishidan qayd etildi.

## Avtomatlashtirilgan release-check natijalari

| Tekshiruv | Natija |
|---|---|
| Python dependency check | PASS — Django 5.2.20, ReportLab 4.5.1 |
| Django system check | PASS — no issues |
| Migration drift check | PASS — No changes detected |
| Django test suite | PASS — 56 tests, OK |
| React production build | PASS — Vite 8.4.2, 2,229 modules transformed |
| Django static collection | PASS — 5 copied, 127 unmodified |
| Release script | PASS — `EduTrack release checks: PASS` |

## Qo'lda tasdiqlangan lokal smoke testlar

- `migrate` barcha migrationlarni muvaffaqiyatli qo'lladi.
- `seed_demo` administrator, o'qituvchi va o'quvchi demo hisoblarini yaratdi.
- Django development server `127.0.0.1:8000` da ishga tushdi.
- Vite development server `127.0.0.1:5173` da ishga tushdi.
- Uchala demo akkaunt bilan login muvaffaqiyatli bajarildi.
- O'qituvchi topshiriq yaratish → o'quvchi topshirish → o'qituvchi baholash → o'quvchi bahoni ko'rish jarayoni muvaffaqiyatli bajarildi.

## Izohlar

- `test_health_endpoint_hides_database_errors` ataylab database xatosi yaratadi. Logdagi `private connection detail` traceback shu testning negative-path logidir; test `ok` bilan yakunlangan va response maxfiy xabarni oshkor qilmagan.
- Test muhiti Django test runner yaratgan vaqtinchalik SQLite bazasidan foydalangan. PostgreSQL production integratsiyasi alohida deploy muhitida tekshirilishi kerak.
- Docker image build, haqiqiy internet orqali SMTP xabari yuborish va public-domain HTTPS deployment ushbu QA run tarkibiga kirmagan.
- Vite npm package version `0.8.0-rc5` ga moslashtirildi; avvalgi build bannerida qolib ketgan `rc4` metadata tuzatildi. Dependency versiyalari o'zgartirilmagan.
