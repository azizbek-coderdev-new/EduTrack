<div align="center">

# 🎓 EduTrack

**Ta’lim jarayonini boshqarish platformasi**

`Django` · `React` · `Vite` · `PostgreSQL`

[Imkoniyatlar](#imkoniyatlar) · [Ishga tushirish](#lokal-ishga-tushirish) · [Testlar](#testlar-va-build) · [Hosting](#malumotlar-bazasi-va-hosting)

</div>

EduTrack o‘quvchilar, o‘qituvchilar va administratorlarga darslar, topshiriqlar, baholar hamda o‘quv natijalarini bir joyda boshqarish imkonini beradi.

## Imkoniyatlar

| O‘quvchi | O‘qituvchi | Administrator |
|---|---|---|
| Topshiriq va javoblar | Topshiriq yaratish va baholash | Foydalanuvchi va guruhlar |
| Baholar va davomat | Mavzular va testlar yaratish | Fanlar va dars biriktiruvlari |
| Test yechish va natijalar | Davomat va materiallar | Jadval va analitika |
| Rivojlanish grafigi, PDF sertifikat | Izohlar va e’lonlar | Hisobotlar va tizim holati |

### v1.1 va v1.2

- Yorug‘ va qorong‘i mavzular, mobil navigatsiya.
- O‘zbek, ingliz va rus tillarini tanlash.
- Haftalik kalendar va topshiriq muddatlari.
- Email va Telegram uchun ixtiyoriy bildirishnoma navbati.
- Kurs mavzulari, ko‘p variantli test konstruktori va avtomatik hisoblash.
- Topshiriq izohlari va fanlar bo‘yicha rivojlanish.
- Kamida bitta baholangan ish va 60% o‘rtacha natijaga ega o‘quvchilar uchun PDF sertifikat.
- Dasturchi rejimida interfeys va API diagnostikasi.

## Tuzilishi

```text
frontend/       React va Vite interfeysi
api/            Django JSON API
accounts/       Hisoblar va profil
academics/      Guruhlar, fanlar, jadval va davomat
assignments/    Topshiriqlar va baholar
learning/       Mavzular, testlar, izohlar va sertifikatlar
config/         Django sozlamalari
scripts/        Loyihani yuritish va reliz vositalari
```

## Lokal ishga tushirish

Python 3.11–3.14 va Node.js 22.12 yoki yangiroq versiyasi kerak.

### Backend

PowerShell orqali loyiha papkasida bajaring.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py seed_demo
.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```

Demo hisoblar faqat lokal namoyish uchun yaratiladi. `seed_demo` ularning kirish ma’lumotlarini terminalda ko‘rsatadi.

### Frontend

Ikkinchi terminalda:

```powershell
Set-Location frontend
npm ci
npm run dev
```

Brauzerda [http://127.0.0.1:5173](http://127.0.0.1:5173) manzilini oching. Vite API so‘rovlarini lokal Django serveriga yo‘naltiradi.

## Testlar va build

```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
.\.venv\Scripts\python.exe manage.py test learning
npm --prefix frontend run build
```

Frontend build `static/react-build/` papkasiga yoziladi. Django build mavjud bo‘lganda uni asosiy sahifada ko‘rsatadi.

Yangi versiyaga o‘tganda `manage.py migrate` buyrug‘ini ham bajaring. Brauzer sinovlari uchun `e2e/` papkasidagi testlar va `requirements-e2e.txt` mavjud.

## Bildirishnomalar

Profil menyusidagi **Bildirishnoma sozlamalari** orqali email yoki Telegram kanalini yoqing. Email uchun hisobda email manzili bo‘lishi kerak. Telegram uchun bot va chat ID kerak bo‘ladi.

Email yetkazish Django email sozlamalaridan foydalanadi. Telegram uchun server muhitida `TELEGRAM_BOT_TOKEN` qiymatini belgilang. Navbatni bitta rejalashtirilgan jarayon orqali muntazam ishga tushiring.

```powershell
.\.venv\Scripts\python.exe manage.py deliver_notifications --limit 100
```

Har bir yozuv uchun beshtagacha urinish amalga oshiriladi. Natijalar va xatolar yetkazish yozuvlarida saqlanadi.

## Ma’lumotlar bazasi va hosting

Lokal ishlashda SQLite, PostgreSQL bilan ishlashda Django’ning PostgreSQL drayveri qo‘llanadi. Supabase PostgreSQL ulanishi uchun `DB_ENGINE=postgresql`, `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER` va `DB_PASSWORD` muhit qiymatlarini moslang.

Frontendni Vercel yoki Netlify’da, Django xizmatini Python serverini qo‘llaydigan hostingda joylashtirish mumkin. Interfeys hozir API’ni bir xil origin orqali chaqiradi. Hosting bosqichida API yo‘naltirish, doimiy fayl saqlash va bildirishnomalar uchun rejalashtirilgan jarayonni sozlash kerak.

## Diagnostika

Vite development rejimida **Debug** paneli so‘nggi interfeys va API xatolarini ko‘rsatadi. API javobidagi request ID xatoni server jurnalidagi yozuv bilan bog‘lashga yordam beradi. Panel production buildda ko‘rsatilmaydi.

## Litsenziya

Loyiha uchun litsenziya hali belgilanmagan.
