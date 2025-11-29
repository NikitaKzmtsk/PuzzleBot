# Документация Puzzlebot - Полный обзор функций

## 📋 Содержание
1. [Стек технологий](#стек-технологий)
2. [Основные функции](#основные-функции)
3. [Управление ботами](#управление-ботами)
4. [Управление постами](#управление-постами)
5. [Сценарии рассылок](#сценарии-рассылок)
6. [CRM интеграция](#crm-интеграция)
7. [Webhook обработка](#webhook-обработка)

---

## 🛠️ Стек технологий

### Backend
- **Django 4.2** - веб-фреймворк
- **Python 3.x** - язык программирования
- **SQLite3** - база данных (по умолчанию)
- **Requests** - HTTP клиент для работы с Telegram API
- **Crispy Forms** - рендеринг форм с Bootstrap

### Frontend
- **HTML5** - разметка
- **Bootstrap 5** - CSS фреймворк
- **Django Templates** - шаблонизация
- **JavaScript** - интерактивность

### Интеграции
- **Telegram Bot API** - управление ботами
- **Bitrix24 API** - CRM интеграция

---

## 🎯 Основные функции

### 1. Аутентификация и авторизация
Система использует встроенную Django аутентификацию с защитой CSRF.

```python
# Все представления требуют авторизации
@login_required
def dashboard(request):
    bots = TelegramBot.objects.filter(owner=request.user)
    return render(request, 'posts/dashboard.html', context)
```

**Особенности:**
- Каждый пользователь видит только свои боты и посты
- Защита от несанкционированного доступа через `owner` проверку
- Автоматическое перенаправление на страницу входа

---

## 🤖 Управление ботами

### Создание бота
Пользователь создает Telegram бота через BotFather и добавляет токен в систему.

```python
class TelegramBot(models.Model):
    name = models.CharField(max_length=100)
    token = models.CharField(max_length=100, unique=True)
    owner = models.ForeignKey(User, on_delete=models.CASCADE)
    webhook_url = models.URLField(blank=True, null=True)
    is_active = models.BooleanField(default=True)
```

**Форма создания:**
```python
class TelegramBotForm(forms.ModelForm):
    class Meta:
        model = TelegramBot
        fields = ['name', 'token']
```

**Файлы:**
- [botmanager/models.py - TelegramBot модель](https://github.com/NikitaKzmtsk/PuzzleBot/blob/main/botmanager/models.py#L42)
- [botmanager/forms.py - TelegramBotForm](https://github.com/NikitaKzmtsk/PuzzleBot/blob/main/botmanager/forms.py#L5)

### Управление Webhook
Система позволяет устанавливать и удалять webhook для получения обновлений.

```python
def set_webhook(self):
    """Устанавливает webhook для бота"""
    url = f"https://api.telegram.org/bot{self.token}/setWebhook"
    payload = {
        'url': self.webhook_url,
        'drop_pending_updates': True
    }
    response = requests.post(url, json=payload, timeout=10)
    return response.json()

def delete_webhook(self):
    """Удаляет webhook"""
    url = f"https://api.telegram.org/bot{self.token}/deleteWebhook"
    response = requests.post(url, timeout=10)
    return response.json()
```

**Файлы:**
- [botmanager/models.py - set_webhook и delete_webhook методы](https://github.com/NikitaKzmtsk/PuzzleBot/blob/main/botmanager/models.py#L68)

### Отправка сообщений
Поддержка различных типов контента: текст, фото, видео, документы.

```python
def send_post(self, chat_id, post):
    """Отправляет пост в Telegram"""
    reply_markup = self.build_inline_keyboard(post)
    
    if post.post_type == 'text':
        return self.send_message(chat_id, post.content, reply_markup)
    elif post.post_type == 'image' and post.image:
        return self.send_photo(chat_id, post.image.path, post.content, reply_markup)
    elif post.post_type == 'video' and post.video:
        return self.send_video(chat_id, post.video.path, post.content, reply_markup)
```

**Файлы:**
- [botmanager/models.py - send_post метод](https://github.com/NikitaKzmtsk/PuzzleBot/blob/main/botmanager/models.py#L104)
- [botmanager/models.py - send_message, send_photo, send_video методы](https://github.com/NikitaKzmtsk/PuzzleBot/blob/main/botmanager/models.py#L155)

### Отслеживание пользователей
Система автоматически регистрирует пользователей при первом взаимодействии.

```python
class BotUser(models.Model):
    bot = models.ForeignKey(TelegramBot, on_delete=models.CASCADE)
    telegram_id = models.BigIntegerField()
    username = models.CharField(max_length=100, blank=True, null=True)
    first_name = models.CharField(max_length=100, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    last_activity = models.DateTimeField(auto_now=True)
```

**Файлы:**
- [botmanager/models.py - BotUser модель](https://github.com/NikitaKzmtsk/PuzzleBot/blob/main/botmanager/models.py#L245)

---

## 📝 Управление постами

### Создание поста
Пользователь может создавать посты с разными типами контента.

```python
class Post(models.Model):
    POST_TYPES = [
        ('text', 'Текст'),
        ('image', 'Изображение'),
        ('video', 'Видео'),
        ('document', 'Документ'),
    ]
    
    bot = models.ForeignKey(TelegramBot, on_delete=models.CASCADE)
    title = models.CharField(max_length=200)
    content = models.TextField()
    post_type = models.CharField(max_length=10, choices=POST_TYPES)
    image = models.ImageField(upload_to='posts/images/', blank=True, null=True)
    video = models.FileField(upload_to='posts/videos/', blank=True, null=True)
    prevent_forwarding = models.BooleanField(default=False)
```

**Файлы:**
- [posts/models.py - Post модель](https://github.com/NikitaKzmtsk/PuzzleBot/blob/main/posts/models.py#L5)
- [posts/forms.py - PostForm](https://github.com/NikitaKzmtsk/PuzzleBot/blob/main/posts/forms.py#L5)

### Кнопки и реакции
Каждый пост может содержать интерактивные кнопки.

```python
class Button(models.Model):
    BUTTON_TYPES = [
        ('reaction', 'Реакция'),
        ('url', 'Ссылка'),
        ('payment', 'Платеж'),
    ]
    
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name='buttons')
    button_type = models.CharField(max_length=10, choices=BUTTON_TYPES)
    text = models.CharField(max_length=50)
    url = models.URLField(blank=True, null=True)
    payment_amount = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True)
```

**Файлы:**
- [posts/models.py - Button и Reaction модели](https://github.com/NikitaKzmtsk/PuzzleBot/blob/main/posts/models.py#L28)
- [posts/forms.py - ButtonForm и ButtonFormSet](https://github.com/NikitaKzmtsk/PuzzleBot/blob/main/posts/forms.py#L20)

### Построение inline-клавиатуры
Система автоматически формирует клавиатуру с учетом количества реакций.

```python
def build_inline_keyboard(self, post):
    """Формирует inline-клавиатуру с учетом реакций"""
    keyboard = []
    buttons = post.buttons.all().order_by('order').annotate(
        reactions_count=Count('reactions')
    )
    
    for button in buttons:
        if button.button_type == 'url':
            keyboard.append([{
                'text': button.text,
                'url': button.url
            }])
        elif button.button_type == 'reaction':
            count = getattr(button, 'reactions_count', 0)
            label = f"{button.text} ({count})" if count else button.text
            keyboard.append([{
                'text': label,
                'callback_data': f'reaction_{post.id}_{button.id}'
            }])
    
    return {'inline_keyboard': keyboard} if keyboard else None
```

**Файлы:**
- [botmanager/models.py - build_inline_keyboard метод](https://github.com/NikitaKzmtsk/PuzzleBot/blob/main/botmanager/models.py#L85)

### Отправка поста всем пользователям
Функция для массовой рассылки.

```python
@login_required
def send_post_confirm(request, pk):
    post = get_object_or_404(Post, pk=pk, bot__owner=request.user)
    bot = post.bot
    
    if request.method == 'POST':
        users = BotUser.objects.filter(bot=bot)
        sent_count = 0
        error_count = 0
        
        for user in users:
            result = bot.send_post(user.telegram_id, post)
            if result.get('ok'):
                sent_count += 1
            else:
                error_count += 1
        
        messages.success(request, f'Пост отправлен {sent_count} пользователям!')
```

**Файлы:**
- [posts/views.py - send_post_confirm представление](https://github.com/NikitaKzmtsk/PuzzleBot/blob/main/posts/views.py#L68)

---

## 🔄 Сценарии рассылок

### Создание сценария
Сценарий - это последовательность постов, отправляемых пользователям с задержками.

```python
class Scenario(models.Model):
    bot = models.ForeignKey(TelegramBot, on_delete=models.CASCADE)
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

class ScenarioStep(models.Model):
    scenario = models.ForeignKey(Scenario, on_delete=models.CASCADE, related_name='steps')
    post = models.ForeignKey(Post, on_delete=models.CASCADE)
    order = models.IntegerField(default=0)
    delay_minutes = models.IntegerField(default=0)
```

**Файлы:**
- [posts/models.py - Scenario и ScenarioStep модели](https://github.com/NikitaKzmtsk/PuzzleBot/blob/main/posts/models.py#L56)
- [posts/forms.py - ScenarioForm и ScenarioStepForm](https://github.com/NikitaKzmtsk/PuzzleBot/blob/main/posts/forms.py#L35)

### Планирование отправок
Система создает очередь отправок для каждого пользователя.

```python
def schedule_scenario_for_users(
    scenario: Scenario,
    users: Iterable[BotUser],
    replace_existing: bool = False,
) -> Tuple[uuid.UUID, int]:
    """Создает очередь отправок для сценария"""
    steps = list(scenario.steps.order_by('order'))
    user_list = list(users)
    
    with transaction.atomic():
        if replace_existing:
            ScenarioDelivery.objects.filter(
                scenario=scenario,
                status=ScenarioDelivery.Status.PENDING,
            ).delete()
        
        run_id = uuid.uuid4()
        now = timezone.now()
        deliveries = []
        
        for bot_user in user_list:
            scheduled_time = now
            for step in steps:
                if step.delay_minutes:
                    scheduled_time += timedelta(minutes=step.delay_minutes)
                
                deliveries.append(
                    ScenarioDelivery(
                        scenario=scenario,
                        step=step,
                        bot_user=bot_user,
                        run_id=run_id,
                        scheduled_at=scheduled_time,
                        status=ScenarioDelivery.Status.PENDING,
                    )
                )
        
        ScenarioDelivery.objects.bulk_create(deliveries, batch_size=500)
    
    return run_id, len(deliveries)
```

**Файлы:**
- [posts/models.py - ScenarioDelivery модель](https://github.com/NikitaKzmtsk/PuzzleBot/blob/main/posts/models.py#L77)
- [posts/services.py - schedule_scenario_for_users функция](https://github.com/NikitaKzmtsk/PuzzleBot/blob/main/posts/services.py#L10)

### Фоновый воркер
Система использует фоновый поток для отправки сообщений по расписанию.

```python
def process_due_deliveries(limit: int = 50) -> Tuple[int, int]:
    """Отправляет готовые к доставке шаги сценариев"""
    now = timezone.now()
    deliveries = ScenarioDelivery.objects.select_related(
        'scenario__bot', 'step__post', 'bot_user'
    ).filter(
        status=ScenarioDelivery.Status.PENDING,
        scheduled_at__lte=now,
        scenario__is_active=True,
    ).order_by('scheduled_at')[:limit]
    
    successes = 0
    failures = 0
    
    for delivery in deliveries:
        bot = delivery.scenario.bot
        post = delivery.step.post
        user = delivery.bot_user
        
        result = bot.send_post(user.telegram_id, post)
        
        if result.get('ok'):
            delivery.status = ScenarioDelivery.Status.SENT
            delivery.sent_at = timezone.now()
            delivery.save()
            successes += 1
        else:
            delivery.status = ScenarioDelivery.Status.FAILED
            delivery.error_message = result.get('description', 'Unknown error')
            delivery.save()
            failures += 1
    
    return successes, failures
```

**Файлы:**
- [posts/services.py - process_due_deliveries функция](https://github.com/NikitaKzmtsk/PuzzleBot/blob/main/posts/services.py#L60)
- [posts/services.py - start_scenario_worker функция](https://github.com/NikitaKzmtsk/PuzzleBot/blob/main/posts/services.py#L110)

### Запуск сценария
Пользователь может запустить сценарий для всех или выбранного количества пользователей.

```python
@login_required
def scenario_start(request, pk):
    scenario = get_object_or_404(Scenario, pk=pk, bot__owner=request.user)
    users = BotUser.objects.filter(bot=scenario.bot)
    
    if request.method == 'POST':
        max_recipients = int(request.POST.get('max_recipients', users.count()))
        selected_users = list(users[:max_recipients])
        
        run_id, total = schedule_scenario_for_users(
            scenario,
            selected_users,
            replace_existing=True,
        )
        
        messages.success(request, f'Сценарий поставлен в очередь: {total} сообщений')
        return redirect('dashboard')
```

**Файлы:**
- [posts/views.py - scenario_start представление](https://github.com/NikitaKzmtsk/PuzzleBot/blob/main/posts/views.py#L130)

---

## 🔗 CRM интеграция

### Bitrix24 интеграция
Система может отправлять новых пользователей в Bitrix24 как лиды.

```python
class CRMIntegration(models.Model):
    CRM_TYPES = [
        ('bitrix24', 'Bitrix24'),
    ]
    
    owner = models.ForeignKey(User, on_delete=models.CASCADE)
    crm_type = models.CharField(max_length=50, choices=CRM_TYPES)
    webhook_url = models.URLField()
    is_active = models.BooleanField(default=True)
    last_synced_at = models.DateTimeField(blank=True, null=True)
```

**Файлы:**
- [botmanager/models.py - CRMIntegration модель](https://github.com/NikitaKzmtsk/PuzzleBot/blob/main/botmanager/models.py#L10)
- [botmanager/forms.py - CRMIntegrationForm](https://github.com/NikitaKzmtsk/PuzzleBot/blob/main/botmanager/forms.py#L24)

### Отправка лида в Bitrix24
При регистрации нового пользователя система отправляет его данные в CRM.

```python
def send_lead_to_bitrix(user):
    """Отправляет пользователя как лид в Bitrix24"""
    integration = CRMIntegration.objects.filter(
        owner=user.bot.owner,
        is_active=True
    ).first()
    
    if not integration:
        return
    
    payload = {
        'fields': {
            'NAME': user.first_name or 'Unknown',
            'LAST_NAME': user.last_name or '',
            'PHONE': [{'VALUE': str(user.telegram_id)}],
            'SOURCE_ID': 'TELEGRAM',
        }
    }
    
    requests.post(integration.webhook_url, json=payload)
    integration.mark_synced()
```

---

## 🔔 Webhook обработка

### Обработчик webhook
Система получает обновления от Telegram через webhook.

```python
@csrf_exempt
@require_POST
def telegram_webhook(request, bot_token):
    """Обработчик webhook для Telegram бота"""
    try:
        bot = TelegramBot.objects.get(token=bot_token)
        update = json.loads(request.body)
        
        if 'message' in update:
            handle_message(bot, update['message'])
        elif 'callback_query' in update:
            handle_callback_query(bot, update['callback_query'])
        
        return JsonResponse({'status': 'ok'})
    except Exception as e:
        logger.error(f"Webhook error: {str(e)}")
        return JsonResponse({'error': str(e)}, status=500)
```

**Файлы:**
- [botmanager/webhook_handlers.py - telegram_webhook обработчик](https://github.com/NikitaKzmtsk/PuzzleBot/blob/main/botmanager/webhook_handlers.py#L8)

### Обработка сообщений
При получении сообщения система регистрирует пользователя и обрабатывает команды.

```python
def handle_message(bot, message):
    """Обрабатывает входящие сообщения"""
    chat_id = message['chat']['id']
    user_id = message['from']['id']
    
    # Сохраняем/обновляем пользователя
    user, created = BotUser.objects.get_or_create(
        bot=bot,
        telegram_id=user_id,
        defaults={
            'username': message['from'].get('username'),
            'first_name': message['from'].get('first_name'),
            'last_name': message['from'].get('last_name'),
        }
    )
    
    if created:
        send_lead_to_bitrix(user)
    
    if 'text' in message:
        text = message['text']
        if text.startswith('/'):
            handle_command(bot, chat_id, text, user)
```

**Файлы:**
- [botmanager/webhook_handlers.py - handle_message функция](https://github.com/NikitaKzmtsk/PuzzleBot/blob/main/botmanager/webhook_handlers.py#L28)

### Обработка реакций
При клике на кнопку реакции система сохраняет выбор пользователя.

```python
def handle_callback_query(bot, callback_query):
    """Обрабатывает callback от inline кнопок"""
    data = callback_query['data']
    user_id = callback_query['from']['id']
    
    if data.startswith('reaction_'):
        parts = data.split('_')
        button_id = parts[2]
        
        button = Button.objects.get(pk=button_id)
        reaction, created = Reaction.objects.get_or_create(
            button=button,
            bot_user=bot_user
        )
        
        if created:
            # Обновляем клавиатуру с новым количеством реакций
            reply_markup = bot.build_inline_keyboard(button.post)
            bot.edit_message_reply_markup(chat_id, message_id, reply_markup)
```

**Файлы:**
- [botmanager/webhook_handlers.py - handle_callback_query функция](https://github.com/NikitaKzmtsk/PuzzleBot/blob/main/botmanager/webhook_handlers.py#L85)

### Команды бота
Система поддерживает базовые команды.

```python
def handle_command(bot, chat_id, command, user):
    """Обрабатывает команды бота"""
    if command == '/start':
        welcome_text = f"👋 Привет, {user.first_name}! Я бот {bot.name}."
        bot.send_message(chat_id=chat_id, text=welcome_text)
    
    elif command == '/help':
        help_text = "📖 Справка по боту..."
        bot.send_message(chat_id=chat_id, text=help_text)
    
    elif command == '/status':
        bot_info = bot.get_bot_info()
        status_text = f"✅ Бот активен"
        bot.send_message(chat_id=chat_id, text=status_text)
```

**Файлы:**
- [botmanager/webhook_handlers.py - handle_command функция](https://github.com/NikitaKzmtsk/PuzzleBot/blob/main/botmanager/webhook_handlers.py#L62)

---

## 📊 Панель управления

### Главный дашборд
Показывает статистику по ботам, постам и сценариям.

```python
@login_required
def dashboard(request):
    bots = TelegramBot.objects.filter(owner=request.user)
    posts = Post.objects.filter(bot__owner=request.user)
    scenarios = Scenario.objects.filter(bot__owner=request.user).annotate(
        steps_count=Count('steps', distinct=True),
        pending_deliveries=Count(
            'deliveries',
            filter=Q(deliveries__status=ScenarioDelivery.Status.PENDING),
            distinct=True,
        ),
    )
    
    context = {
        'bots': bots,
        'posts': posts,
        'scenarios': scenarios,
    }
    return render(request, 'posts/dashboard.html', context)
```

**Файлы:**
- [posts/views.py - dashboard представление](https://github.com/NikitaKzmtsk/PuzzleBot/blob/main/posts/views.py#L15)

---

## ⚙️ Конфигурация

### Основные настройки
```python
# settings.py
LANGUAGE_CODE = 'ru-ru'
TIME_ZONE = 'Europe/Moscow'

# Сценарный воркер
SCENARIO_WORKER_ENABLED = True
SCENARIO_WORKER_INTERVAL = 60  # секунды
SCENARIO_WORKER_BATCH_SIZE = 50  # сообщений за итерацию
SCENARIO_WORKER_COMMANDS = {'runserver'}
```

**Файлы:**
- [puzzlebot_project/settings.py - конфигурация проекта](https://github.com/NikitaKzmtsk/PuzzleBot/blob/main/puzzlebot_project/settings.py)

---

## 🔐 Безопасность

- **CSRF защита** на всех POST запросах
- **Проверка владельца** для всех ресурсов
- **Защита от пересылки** для чувствительного контента
- **Логирование** всех операций
- **Обработка ошибок** с graceful fallback

**Файлы:**
- [botmanager/webhook_handlers.py - @csrf_exempt для webhook](https://github.com/NikitaKzmtsk/PuzzleBot/blob/main/botmanager/webhook_handlers.py#L7)
- [posts/views.py - @login_required декораторы](https://github.com/NikitaKzmtsk/PuzzleBot/blob/main/posts/views.py#L14)

---

## 📱 Примеры использования

### Создание и отправка поста
1. Пользователь создает пост через веб-интерфейс
2. Добавляет кнопки с реакциями или ссылками
3. Нажимает "Отправить" - пост отправляется всем пользователям бота
4. Пользователи могут кликать на кнопки, система отслеживает реакции

### Создание сценария рассылки
1. Пользователь создает сценарий и добавляет шаги
2. Каждый шаг - это пост с задержкой перед отправкой
3. Запускает сценарий для всех или выбранного количества пользователей
4. Система автоматически отправляет сообщения по расписанию
5. Пользователь может отслеживать статус отправок

### Интеграция с CRM
1. Пользователь настраивает webhook URL Bitrix24
2. При регистрации нового пользователя в боте
3. Система автоматически создает лид в Bitrix24
4. Данные синхронизируются для дальнейшей работы с клиентом

---

## 📚 Дополнительные ресурсы

### Основные файлы проекта
- [GitHub репозиторий](https://github.com/NikitaKzmtsk/PuzzleBot)
- [botmanager/models.py](https://github.com/NikitaKzmtsk/PuzzleBot/blob/main/botmanager/models.py) - модели ботов и пользователей
- [botmanager/views.py](https://github.com/NikitaKzmtsk/PuzzleBot/blob/main/botmanager/views.py) - представления управления ботами
- [botmanager/webhook_handlers.py](https://github.com/NikitaKzmtsk/PuzzleBot/blob/main/botmanager/webhook_handlers.py) - обработка webhook от Telegram
- [posts/models.py](https://github.com/NikitaKzmtsk/PuzzleBot/blob/main/posts/models.py) - модели постов и сценариев
- [posts/views.py](https://github.com/NikitaKzmtsk/PuzzleBot/blob/main/posts/views.py) - представления управления постами
- [posts/services.py](https://github.com/NikitaKzmtsk/PuzzleBot/blob/main/posts/services.py) - сервисы для сценариев
- [puzzlebot_project/settings.py](https://github.com/NikitaKzmtsk/PuzzleBot/blob/main/puzzlebot_project/settings.py) - конфигурация Django

---

**Версия документации:** 1.0  
**Последнее обновление:** 2025-11-29
