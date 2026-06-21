# 🚀 Руководство по деплою Puzzlebot на облачные платформы

## Обзор

Я настроил деплой для следующих платформ:
- ✅ **Railway** (рекомендуется - самый простой)
- ✅ **Render** (бесплатный tier)
- ✅ **Heroku** (классика)
- ✅ **Vercel** (для небольших проектов)
- ✅ **PythonAnywhere** (простота)

---

## 1. Railway 🚂 (РЕКОМЕНДУЕТСЯ)

**Почему Railway:**
- ✅ Очень простой деплой (один клик)
- ✅ Бесплатный tier ($5 кредит/месяц)
- ✅ Автоматическая PostgreSQL база
- ✅ Поддержка переменных окружения
- ✅ Автоматический HTTPS

### Шаг 1: Подготовка

```bash
# Убедитесь что все файлы закоммичены
git init
git add .
git commit -m "Initial commit"
```

### Шаг 2: Деплой

1. Зайдите на https://railway.app
2. Нажмите "Start a New Project"
3. Выберите "Deploy from GitHub repo"
4. Выберите ваш репозиторий
5. Railway автоматически обнаружит Django

### Шаг 3: Настройка переменных окружения

В Railway Dashboard → Variables добавьте:

```env
DJANGO_SETTINGS_MODULE=puzzlebot_project.settings_prod
SECRET_KEY=ваш-секретный-ключ
DEBUG=False
ALLOWED_HOSTS=*.railway.app
GROQ_API_KEY=ваш-groq-ключ
```

### Шаг 4: Добавьте PostgreSQL

1. В Railway нажмите "+ New"
2. Выберите "Database" → "PostgreSQL"
3. Railway автоматически создаст DATABASE_URL

### Шаг 5: Готово!

Railway даст вам URL типа: `https://puzzlebot-production.up.railway.app`

---

## 2. Render 🎨 (Бесплатный)

**Почему Render:**
- ✅ Бесплатный tier (ограничения: 750 часов/месяц)
- ✅ Простой интерфейс
- ✅ Автоматическая база данных
- ✅ SSL из коробки

### Деплой

1. Зайдите на https://render.com
2. Нажмите "New +" → "Web Service"
3. Подключите GitHub репозиторий
4. Выберите:
   - **Name:** puzzlebot
   - **Environment:** Python 3
   - **Build Command:** `pip install -r requirements.txt && python manage.py collectstatic --noinput`
   - **Start Command:** `gunicorn puzzlebot_project.wsgi`

5. Добавьте переменные окружения:

```env
DJANGO_SETTINGS_MODULE=puzzlebot_project.settings_prod
SECRET_KEY=ваш-секретный-ключ
DEBUG=False
PYTHON_VERSION=3.11.9
```

6. Добавьте PostgreSQL:
   - "New +" → "PostgreSQL"
   - Скопируйте Internal Database URL
   - Добавьте как переменную `DATABASE_URL`

### Бесплатный tier

- ⚠️ Засыпает после 15 минут бездействия
- ⚠️ Первый запрос может быть медленным (30-60 сек)

---

## 3. Heroku 🟣 (Классика)

**Почему Heroku:**
- ✅ Проверенная платформа
- ✅ Отличная документация
- ✅ Много аддонов
- ❌ Больше нет бесплатного tier ($5/месяц минимум)

### Установка Heroku CLI

```bash
# Windows
# Скачайте с https://devcenter.heroku.com/articles/heroku-cli

# Логин
heroku login
```

### Деплой

```bash
# Создайте приложение
heroku create puzzlebot-yourname

# Добавьте PostgreSQL
heroku addons:create heroku-postgresql:mini

# Настройте переменные
heroku config:set DJANGO_SETTINGS_MODULE=puzzlebot_project.settings_prod
heroku config:set SECRET_KEY=ваш-секретный-ключ
heroku config:set DEBUG=False
heroku config:set GROQ_API_KEY=ваш-groq-ключ

# Деплой
git push heroku main

# Миграции
heroku run python manage.py migrate

# Создайте админа
heroku run python manage.py createsuperuser

# Откройте
heroku open
```

### Масштабирование

```bash
# Увеличьте количество воркеров
heroku ps:scale web=1 worker=1
```

---

## 4. Vercel ⚡ (Быстрый)

**Почему Vercel:**
- ✅ Очень быстрый
- ✅ Бесплатный tier
- ✅ Отличная CDN
- ⚠️ Ограничения для Django (лучше для API)

### Деплой

1. Установите Vercel CLI:

```bash
npm install -g vercel
```

2. Деплой:

```bash
vercel
```

3. Настройте переменные в Vercel Dashboard

⚠️ **Важно:** Vercel использует serverless функции, поэтому:
- База данных должна быть внешней (Supabase, PlanetScale)
- Файлы нужно хранить в S3/Cloudinary
- Ограничение на размер функций (50MB)

---

## 5. PythonAnywhere 🐍 (Простота)

**Почему PythonAnywhere:**
- ✅ Очень простой для новичков
- ✅ Бесплатный tier
- ✅ Не засыпает
- ✅ Веб-консоль в браузере

### Деплой

1. Зайдите на https://www.pythonanywhere.com
2. Создайте аккаунт
3. Web → Add a new web app
4. Выберите "Manual configuration" → Python 3.11
5. В консоли:

```bash
# Клонируйте репозиторий
cd ~
git clone https://github.com/your-username/puzzlebot.git
cd puzzlebot

# Создайте виртуальное окружение
mkvirtualenv puzzlebot --python=python3.11
pip install -r requirements.txt

# Миграции
python manage.py migrate
python manage.py collectstatic
python manage.py createsuperuser
```

6. Настройте WSGI файл:

```python
import os
import sys

path = '/home/yourusername/puzzlebot'
if path not in sys.path:
    sys.path.append(path)

os.environ['DJANGO_SETTINGS_MODULE'] = 'puzzlebot_project.settings_prod'

from django.core.wsgi import get_wsgi_application
application = get_wsgi_application()
```

7. Настройте Static files в веб-интерфейсе:
   - URL: `/static/`
   - Directory: `/home/yourusername/puzzlebot/staticfiles/`

8. Reload веб-приложение

---

## Сравнение платформ

| Платформа | Цена | Сложность | Скорость | База данных | Рекомендация |
|-----------|------|-----------|----------|-------------|--------------|
| **Railway** | $5 бесплатно | ⭐ Легко | ⚡ Быстро | ✅ PostgreSQL | 🏆 Лучший выбор |
| **Render** | Бесплатно | ⭐ Легко | 🐌 Засыпает | ✅ PostgreSQL | 💰 Для экономии |
| **Heroku** | От $5/мес | ⭐⭐ Средне | ⚡ Быстро | ✅ PostgreSQL | 🏢 Для бизнеса |
| **Vercel** | Бесплатно | ⭐⭐⭐ Сложно | ⚡⚡ Очень быстро | ❌ Внешняя | 🚀 Для API |
| **PythonAnywhere** | Бесплатно | ⭐ Очень легко | 🐢 Медленно | ⚠️ MySQL | 👶 Для новичков |

---

## Настройка Webhook для Telegram

После деплоя настройте webhook для ваших ботов:

```python
# В Django shell или через админку
from botmanager.models import TelegramBot

bot = TelegramBot.objects.get(id=1)
bot.webhook_url = 'https://your-app.railway.app/webhook/bot/YOUR_BOT_TOKEN/'
bot.set_webhook()
```

Или через curl:

```bash
curl -X POST "https://api.telegram.org/botYOUR_BOT_TOKEN/setWebhook" \
     -d "url=https://your-app.railway.app/webhook/bot/YOUR_BOT_TOKEN/"
```

---

## Переменные окружения

Обязательные переменные для всех платформ:

```env
# Django
DJANGO_SETTINGS_MODULE=puzzlebot_project.settings_prod
SECRET_KEY=ваш-секретный-ключ-минимум-50-символов
DEBUG=False
ALLOWED_HOSTS=*.railway.app,*.onrender.com

# Database (автоматически на Railway/Render/Heroku)
DATABASE_URL=postgresql://user:pass@host:5432/dbname

# LLM API Keys (опционально)
GROQ_API_KEY=gsk_ваш_ключ
OPENAI_API_KEY=sk-ваш_ключ
ANTHROPIC_API_KEY=sk-ant-ваш_ключ
GOOGLE_API_KEY=ваш_ключ
```

### Генерация SECRET_KEY

```python
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

---

## Частые проблемы

### 1. Static files не загружаются

**Решение:**
```bash
python manage.py collectstatic --noinput
```

Добавьте в settings_prod.py:
```python
STATICFILES_STORAGE = 'whitenoise.storage.CompressedManifestStaticFilesStorage'
```

### 2. Database connection error

**Решение:**
- Проверьте переменную `DATABASE_URL`
- Убедитесь что PostgreSQL добавлен
- Проверьте что psycopg2-binary установлен

### 3. Secret key warning

**Решение:**
```bash
# Установите переменную окружения
SECRET_KEY=сгенерированный-ключ
```

### 4. ALLOWED_HOSTS error

**Решение:**
```python
ALLOWED_HOSTS = ['*']  # Для теста
# Или конкретные домены
ALLOWED_HOSTS = ['yourapp.railway.app', 'www.yourdomain.com']
```

### 5. Webhook не работает

**Решение:**
1. Проверьте что URL доступен: `curl https://your-app.com/webhook/bot/TOKEN/`
2. Проверьте логи: `heroku logs --tail` или в dashboard
3. Убедитесь что webhook установлен: `curl https://api.telegram.org/botTOKEN/getWebhookInfo`

---

## Мониторинг и логи

### Railway
```bash
railway logs
```

### Render
Dashboard → Logs (в реальном времени)

### Heroku
```bash
heroku logs --tail
heroku logs --source app
```

### PythonAnywhere
Web → Log files → Error log

---

## Следующие шаги

После успешного деплоя:

1. ✅ Создайте суперпользователя
2. ✅ Настройте webhook для ботов
3. ✅ Загрузите статические файлы
4. ✅ Настройте домен (опционально)
5. ✅ Настройте мониторинг
6. ✅ Настройте бэкапы БД

---

## Рекомендация для начала

**Для быстрого старта выберите Railway:**

1. Зарегистрируйтесь на https://railway.app
2. Подключите GitHub репозиторий
3. Добавьте PostgreSQL
4. Настройте переменные окружения
5. Готово! 🎉

**Бюджет:** ~$5/месяц (бесплатно первый месяц)

---

## Нужна помощь?

Если возникли проблемы:
1. Проверьте логи платформы
2. Убедитесь что все переменные окружения настроены
3. Проверьте что миграции применены
4. Проверьте что static files собраны

**Готово!** Ваше приложение доступно в интернете 🚀
