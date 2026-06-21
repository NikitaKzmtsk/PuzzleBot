# 🚀 Быстрый деплой за 5 минут (Railway)

## Шаг 1: Подготовка (2 минуты)

```bash
# 1. Инициализируйте Git (если ещё не сделали)
git init

# 2. Добавьте файлы
git add .

# 3. Сделайте коммит
git commit -m "Initial commit for deployment"

# 4. Создайте репозиторий на GitHub
# Перейдите на github.com и создайте новый репозиторий

# 5. Свяжите с GitHub
git remote add origin https://github.com/ваш-username/puzzlebot.git
git branch -M main
git push -u origin main
```

---

## Шаг 2: Деплой на Railway (3 минуты)

### 1. Зарегистрируйтесь
- Перейдите на https://railway.app
- Нажмите "Login" → "Login with GitHub"

### 2. Создайте проект
- Нажмите "New Project"
- Выберите "Deploy from GitHub repo"
- Выберите ваш репозиторий `puzzlebot`

### 3. Настройте переменные окружения
Нажмите на ваш сервис → Variables → Raw Editor и вставьте:

```env
DJANGO_SETTINGS_MODULE=puzzlebot_project.settings_prod
SECRET_KEY=django-insecure-замените-на-свой-секретный-ключ-минимум-50-символов
DEBUG=False
ALLOWED_HOSTS=*.railway.app
GROQ_API_KEY=ваш-groq-ключ-если-есть
```

### 4. Добавьте базу данных
- В проекте нажмите "+ New"
- Выберите "Database" → "Add PostgreSQL"
- Railway автоматически создаст переменную `DATABASE_URL`

### 5. Деплой завершён! ✅
- Railway покажет URL вашего приложения
- Обычно это: `https://puzzlebot-production.up.railway.app`

---

## Шаг 3: Первый запуск

### 1. Откройте консоль Railway
- В Railway Dashboard нажмите на ваш сервис
- Откройте вкладку "Deployments"
- Нажмите на последний деплой → "View Logs"

### 2. Создайте администратора
Railway автоматически запустит миграции при деплое.

Для создания админа используйте веб-интерфейс после первого входа или команду через Railway CLI:

```bash
# Установите Railway CLI
npm install -g @railway/cli

# Логин
railway login

# Подключитесь к проекту
railway link

# Создайте админа
railway run python manage.py createsuperuser
```

### 3. Готово!
Откройте ваш URL в браузере и увидите страницу авторизации.

---

## Шаг 4: Настройка Telegram бота

1. Зайдите в админку: `https://ваш-url.railway.app/admin/`
2. Создайте бота через веб-интерфейс
3. Настройте webhook:

```bash
curl -X POST "https://api.telegram.org/botВАШ_ТОКЕН/setWebhook" \
     -d "url=https://ваш-url.railway.app/webhook/bot/ВАШ_ТОКЕН/"
```

---

## Альтернатива: Render (Бесплатно)

Если Railway закончился бесплатный кредит:

### 1. Зайдите на Render
https://render.com → Sign Up with GitHub

### 2. Создайте Web Service
- New + → Web Service
- Подключите ваш репозиторий
- Name: `puzzlebot`
- Build Command: `pip install -r requirements.txt && python manage.py collectstatic --noinput`
- Start Command: `gunicorn puzzlebot_project.wsgi`

### 3. Добавьте переменные
В разделе Environment добавьте те же переменные что и для Railway

### 4. Добавьте PostgreSQL
- New + → PostgreSQL
- Скопируйте Internal Database URL
- Добавьте как переменную `DATABASE_URL` в Web Service

### 5. Готово!
⚠️ Бесплатный tier засыпает после 15 минут бездействия

---

## Проверка деплоя

Откройте в браузере:
```
https://ваш-url/
```

Должна открыться страница авторизации Puzzlebot.

---

## Что дальше?

✅ Ваше приложение работает в интернете!  
✅ База данных PostgreSQL настроена  
✅ Статические файлы обслуживаются через Whitenoise  
✅ HTTPS включен автоматически  

**Следующие шаги:**
1. Настройте ботов через веб-интерфейс
2. Настройте webhook для каждого бота
3. Загрузите базу знаний для AI
4. Настройте CRM интеграцию (опционально)

---

## Бюджет

- **Railway:** $5 бесплатно первый месяц, потом ~$5/месяц
- **Render:** Бесплатно навсегда (с ограничениями)
- **Heroku:** От $5/месяц

---

## Проблемы?

### Приложение не запускается
```bash
# Проверьте логи
railway logs  # для Railway
# или в Render Dashboard → Logs
```

### Static files не загружаются
Убедитесь что:
1. `whitenoise` установлен в requirements.txt ✅
2. `DJANGO_SETTINGS_MODULE=puzzlebot_project.settings_prod` ✅
3. Команда `collectstatic` запускается при деплое ✅

### Database error
Убедитесь что PostgreSQL добавлен и переменная `DATABASE_URL` существует.

---

**Поздравляю! 🎉 Ваш Puzzlebot в продакшене!**
