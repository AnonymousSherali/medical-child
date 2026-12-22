# NeuroMonitor - Yangi tug'ilganlar neyrodiagnostika tizimi

## Loyiha haqida

NeuroMonitor - chala tug'ilgan yangi tug'ilgan chaqaloqlarda markaziy asab tizimining perinatal shikastlanishlarini diagnostika qilishda neyro-spetsifik oqsillarning klinik ahamiyatini o'rganish va monitoring qilish uchun mo'ljallangan tibbiy axborot tizimi.

## Maqsad

Chala tug'ilgan yangi tug'ilganlar markaziy asab tizimidagi perinatal shikastlanishlarni erta aniqlash va monitoring qilish uchun zamonaviy raqamli platforma yaratish, neyro-spetsifik oqsillar (NSE, S100B va boshqalar) ko'rsatkichlarini kuzatish va tahlil qilish.

## Asosiy imkoniyatlar

### 1. Bemor ma'lumotlarini boshqarish
- Yangi tug'ilganlarni ro'yxatga olish (karta raqami, jinsi, tug'ilgan sana)
- Tug'ilish parametrlari: gestatsion yoshi, og'irligi, bo'yi, bosh aylanasi, Apgar
- Ona ma'lumotlari va tibbiy tarix yuritish
- Ism, familiya, karta raqami bo'yicha qidiruv va status filtri
- Chala tug'ilganlarni avtomatik belgilash (< 37 hafta)

### 2. Monitoring tizimi
- Bemor uchun monitoring sessiyasini boshlash va yakunlash
- Hayotiy ko'rsatkichlar: yurak urishi, nafas olish, harorat, qon bosimi, SpO2
- Nevrologik baholash: ong darajasi, mushak tonusi, reflekslar, tutqanoq faolligi
- Kiritilgan qiymatlarni fiziologik chegaralar bo'yicha tekshirish

### 3. Laboratoriya
- Tahlil buyurtmalarini yaratish va holatini kuzatish
- Neyro-spetsifik oqsillar natijalari: NSE, S100B, GFAP
- Me'yoriy diapazon asosida chetlashishni avtomatik aniqlash
- Qon tahlili ko'rsatkichlari: Hb, RBC, WBC, PLT, glyukoza, kreatinin, bilirubin
- Tur va holat bo'yicha filtrlash

### 4. Analitika va hisobotlar
- Umumiy ko'rsatkichlar: bemorlar, tahlillar, chetlashgan natijalar, faol monitoring
- Klinik o'rtachalar: gestatsion yosh, tug'ilish og'irligi, chala tug'ilganlar soni
- Neyro-oqsillar bo'yicha taqsimot va chetlashish ulushi
- CSV eksport (Excel'da ochiladi): bemorlar va neyro-oqsil natijalari
- Excel (.xlsx) hisobotlar: bemor xulosasi, neyro-oqsillar trendi, davr statistikasi
- Kunlik statistika tarixi (`collect_statistics` buyrug'i)

### 5. Foydalanuvchilar va xavfsizlik

| Amal | Shifokor | Hamshira | Laborant | Administrator |
|---|:-:|:-:|:-:|:-:|
| Ma'lumotlarni ko'rish | ✓ | ✓ | ✓ | ✓ |
| Bemor qo'shish / tahrirlash | ✓ | — | — | ✓ |
| Tibbiy tarixga yozuv | ✓ | ✓ | — | ✓ |
| Monitoring, hayotiy ko'rsatkichlar | ✓ | ✓ | — | ✓ |
| Nevrologik baholash | ✓ | — | — | ✓ |
| Tahlil buyurtmasi | ✓ | — | — | ✓ |
| Laboratoriya natijalari | ✓ | — | ✓ | ✓ |
| Eksport va hisobotlar | ✓ | — | — | ✓ |
| Audit jurnali | — | — | — | ✓ |

Jadvalni o'zgartirish: `apps/core/permissions.py`.

- Audit jurnali: kim, qachon, qaysi qiymatni nimadan nimaga o'zgartirgani, kirishlar va eksportlar
- 5 marta xato paroldan keyin 15 daqiqalik blok (sayt va admin panel uchun)
- Content-Security-Policy (nonce), tashqi CDN yo'q, bemor sahifalari keshlanmaydi
- Hisobot fayllari faqat ruxsati bor xodimga beriladi
- Yangi xodim hisobini faqat administrator yaratadi

### 6. Interfeys
- Zamonaviy dizayn: yon menyu, yorug'/qorong'i rejim, mobil qurilmalarga moslashgan
- Grafiklar (Chart.js): gestatsion yosh taqsimoti, har bir neyro-oqsil dinamikasi
  me'yor chiziqlari bilan, hayotiy ko'rsatkichlar, analitika
- Bosh sahifada "E'tibor talab qiladi" — me'yordan chetlashgan so'nggi natijalar
- "Yordam va atamalar" sahifasi: ish tartibi, FAQ, tibbiy atamalar lug'ati (NSE, S100B, GFAP, Apgar)
- Tibbiy maydonlar yonida tushuntirish belgilari, bemor kartasini chop etish

### Hozircha yo'q
- PDF hisobot (bemor kartasini brauzerdan PDF qilib chop etish mumkin)
- Avtomatik ogohlantirishlar (SMS/email), xavfni prognozlash, tashqi laboratoriya tizimlaridan import

## Texnologiyalar

Django 5.2 LTS, SQLite yoki PostgreSQL, WhiteNoise, openpyxl, crispy-forms, Bootstrap 5.3, Chart.js 4,
Font Awesome 6, Inter shrifti. Barcha frontend kutubxonalar `static/vendor/` ichida — internet kerak emas.

## Testlar

```bash
python manage.py test --parallel
```

## O'rnatish

Talab: **Python 3.10+**.

```bash
git clone https://github.com/AnonymousSherali/medical-child.git
cd medical-child
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py seed_demo      # ixtiyoriy: o'ylab topilgan demo bemorlar
python manage.py runserver
```

`http://localhost:8000` manzilini oching. Windows uchun batafsil: [WINDOWS_SETUP.md](WINDOWS_SETUP.md).
Serverga joylash: [SETUP.md](SETUP.md).

## Loyiha tuzilishi

```
medical-child/
├── apps/
│   ├── core/              # Ruxsatlar, audit, middleware, yordam
│   ├── patients/          # Bemorlar moduli
│   ├── monitoring/        # Monitoring tizimi
│   ├── laboratory/        # Laboratoriya moduli
│   ├── analytics/         # Analitika va hisobotlar
│   └── users/            # Foydalanuvchilar va huquqlar
├── config/               # Django sozlamalari
├── static/              # Statik fayllar (CSS, JS, rasmlar)
├── templates/           # HTML shablonlar
├── media/              # Yuklangan fayllar
├── requirements.txt    # Python bog'liqliklari
└── manage.py          # Django boshqaruv skripti
```

## Xatolar va takliflar

[GitHub Issues](https://github.com/AnonymousSherali/medical-child/issues)

---

**Eslatma**: Tizim tibbiy xodimlarga yordamchi vosita. Yakuniy diagnostik qarorni faqat malakali shifokor qabul qiladi.
