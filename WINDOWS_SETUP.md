# Windows uchun o'rnatish

Kerak: Windows 10/11, [Python 3.10+](https://www.python.org/downloads/) ("Add to PATH" belgilang), Git.

```cmd
git clone https://github.com/AnonymousSherali/medical-child.git
cd medical-child
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Brauzerda http://localhost:8000 ni oching. Demo bemorlar kerak bo'lsa: `python manage.py seed_demo`.

## Eski versiyadan yangilash

```cmd
copy db.sqlite3 db.sqlite3.bak
git pull
venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
```

## Muammolar

- **`running scripts is disabled` (PowerShell)** — CMD oynasidan foydalaning yoki
  `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.
- **`No matching distribution found for Django==5.2...`** — Python eski. `python --version` 3.10 yoki yuqori bo'lsin.
- **Port band** — `python manage.py runserver 8080`.
- **"Juda ko'p muvaffaqiyatsiz urinish"** — 15 daqiqa kuting. Parol unutilgan bo'lsa:
  `python manage.py changepassword LOGIN`.
