import uuid

from django.db import models
from botmanager.models import TelegramBot, BotUser

class Post(models.Model):
    POST_TYPES = [
        ('text', 'Текст'),
        ('image', 'Изображение'),
        ('video', 'Видео'),
        ('document', 'Документ'),
    ]
    
    bot = models.ForeignKey(TelegramBot, on_delete=models.CASCADE, verbose_name="Бот")
    title = models.CharField(max_length=200, verbose_name="Заголовок")
    content = models.TextField(verbose_name="Содержание")
    post_type = models.CharField(max_length=10, choices=POST_TYPES, default='text', verbose_name="Тип поста")
    image = models.ImageField(upload_to='posts/images/', blank=True, null=True, verbose_name="Изображение")
    video = models.FileField(upload_to='posts/videos/', blank=True, null=True, verbose_name="Видео")
    document = models.FileField(upload_to='posts/documents/', blank=True, null=True, verbose_name="Документ")
    prevent_forwarding = models.BooleanField(default=False, verbose_name="Запретить пересылку")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата создания")
    
    def __str__(self):
        return self.title
    
    class Meta:
        verbose_name = "Пост"
        verbose_name_plural = "Посты"

class Button(models.Model):
    BUTTON_TYPES = [
        ('reaction', 'Реакция'),
        ('url', 'Ссылка'),
        ('payment', 'Платеж'),
    ]
    
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name='buttons', verbose_name="Пост")
    button_type = models.CharField(max_length=10, choices=BUTTON_TYPES, verbose_name="Тип кнопки")
    text = models.CharField(max_length=50, verbose_name="Текст кнопки")
    url = models.URLField(blank=True, null=True, verbose_name="URL")
    payment_amount = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True, verbose_name="Сумма платежа")
    order = models.IntegerField(default=0, verbose_name="Порядок")
    
    class Meta:
        ordering = ['order']
        verbose_name = "Кнопка"
        verbose_name_plural = "Кнопки"
    
    def __str__(self):
        return f"{self.text} ({self.get_button_type_display()})"


class Reaction(models.Model):
    button = models.ForeignKey(Button, on_delete=models.CASCADE, related_name='reactions', verbose_name="Кнопка")
    bot_user = models.ForeignKey(BotUser, on_delete=models.CASCADE, related_name='reactions', verbose_name="Пользователь бота")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Создано")

    class Meta:
        unique_together = ('button', 'bot_user')
        verbose_name = "Реакция"
        verbose_name_plural = "Реакции"

    def __str__(self):
        return f"{self.bot_user} -> {self.button}"

class Scenario(models.Model):
    bot = models.ForeignKey(TelegramBot, on_delete=models.CASCADE, verbose_name="Бот")
    name = models.CharField(max_length=100, verbose_name="Название")
    description = models.TextField(blank=True, verbose_name="Описание")
    is_active = models.BooleanField(default=True, verbose_name="Активен")
    
    def __str__(self):
        return self.name
    
    class Meta:
        verbose_name = "Сценарий"
        verbose_name_plural = "Сценарии"

class ScenarioStep(models.Model):
    scenario = models.ForeignKey(Scenario, on_delete=models.CASCADE, related_name='steps', verbose_name="Сценарий")
    post = models.ForeignKey(Post, on_delete=models.CASCADE, verbose_name="Пост")
    order = models.IntegerField(default=0, verbose_name="Порядок")
    delay_minutes = models.IntegerField(default=0, verbose_name="Задержка (минуты)")
    
    class Meta:
        ordering = ['order']
        verbose_name = "Шаг сценария"
        verbose_name_plural = "Шаги сценария"
    
    def __str__(self):
        return f"{self.scenario.name} - Шаг {self.order}"


class ScenarioDelivery(models.Model):
    class Status(models.TextChoices):
        PENDING = 'pending', 'В очереди'
        SENT = 'sent', 'Отправлено'
        FAILED = 'failed', 'Ошибка'

    scenario = models.ForeignKey(
        Scenario,
        on_delete=models.CASCADE,
        related_name='deliveries',
        verbose_name="Сценарий"
    )
    step = models.ForeignKey(
        ScenarioStep,
        on_delete=models.CASCADE,
        related_name='deliveries',
        verbose_name="Шаг"
    )
    bot_user = models.ForeignKey(
        BotUser,
        on_delete=models.CASCADE,
        related_name='scenario_deliveries',
        verbose_name="Пользователь бота"
    )
    run_id = models.UUIDField(default=uuid.uuid4, editable=False, verbose_name="ID запуска")
    scheduled_at = models.DateTimeField(verbose_name="Запланировано на")
    sent_at = models.DateTimeField(blank=True, null=True, verbose_name="Отправлено")
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        verbose_name="Статус"
    )
    error_message = models.TextField(blank=True, verbose_name="Сообщение об ошибке")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Создано")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Обновлено")

    class Meta:
        ordering = ['scheduled_at']
        verbose_name = "Отправка сценария"
        verbose_name_plural = "Отправки сценариев"
        indexes = [
            models.Index(fields=['status', 'scheduled_at']),
            models.Index(fields=['run_id']),
        ]

    def __str__(self):
        return f"{self.scenario.name} -> {self.bot_user.telegram_id} ({self.get_status_display()})"