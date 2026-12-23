# O'rnatish va serverga joylash

## Development

README'dagi qadamlar yetarli: SQLite avtomatik ishlatiladi, `.env` shart emas.

### Yangilash (eski versiyadan)

```bash
cp db.sqlite3 db.sqlite3.bak       # Windows: copy db.sqlite3 db.sqlite3.bak
pip install -r requirements.txt
python manage.py migrate
```

Migratsiya bitta bemordagi ortiqcha faol monitoring sessiyalarini yakunlaydi (eng yangisi faol qoladi).
Yangilangach, xodimlarning rollarini tekshiring — endi ruxsatlar rolga bog'liq.

## Production

```bash
pip install -r requirements-full.txt
cp .env.example .env
```

`.env` ichida:

| O'zgaruvchi | Izoh |
|---|---|
| `DJANGO_DEBUG=0` | majburiy |
| `DJANGO_SECRET_KEY` | majburiy, busiz ilova ishga tushmaydi |
| `DJANGO_ALLOWED_HOSTS` | domen, masalan `neuro.example.uz` |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | `https://neuro.example.uz` |
| `DJANGO_TRUST_PROXY=1` | faqat nginx/Railway kabi proksi ortida |
| `DJANGO_HSTS_SECONDS` | HTTPS barqaror ishlagach `31536000` |
| `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` | PostgreSQL |

```bash
python manage.py migrate
python manage.py collectstatic --noinput
python manage.py check --deploy
gunicorn config.wsgi --workers 3
```

Statik fayllarni WhiteNoise beradi. `media/` papkasini nginx orqali **ochmang**: u yerda bemor hisobotlari bor,
ularni ilovaning o'zi ruxsatni tekshirib beradi.

### Muntazam vazifalar

```cron
55 23 * * * cd /srv/medical-child && venv/bin/python manage.py collect_statistics
30 2 * * *  pg_dump neuromonitor_db | gzip > /backup/neuro-$(date +\%F).sql.gz
0 3 * * 0   cd /srv/medical-child && venv/bin/python manage.py clearsessions
```

Holat tekshiruvi: `GET /healthz/` → `{"status": "ok"}`.
