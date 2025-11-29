from django.core.management.base import BaseCommand
from botmanager.models import TelegramBot, BotUser
from botmanager.crm import send_lead_to_bitrix
from django.db.models import Q
import requests
import time
from django.utils import timezone

class Command(BaseCommand):
    help = 'Запускает бота в режиме long polling'

    def add_arguments(self, parser):
        parser.add_argument(
            '--bot',
            dest='bot_identifier',
            help='Название, ID или токен бота. По умолчанию берётся первый активный бот.',
        )

    def handle(self, *args, **options):
        bots = TelegramBot.objects.filter(is_active=True)

        identifier = options.get('bot_identifier')
        bot = None

        if identifier:
            bot_filter = Q(name__iexact=identifier) | Q(token=identifier)
            if identifier.isdigit():
                bot_filter |= Q(pk=int(identifier))
            bot = bots.filter(bot_filter).first()
            if not bot:
                self.stdout.write(self.style.ERROR(f"❌ Бот '{identifier}' не найден среди активных."))
                return
        else:
            bot = bots.first()

        if not bot:
            self.stdout.write(self.style.ERROR("❌ Активные боты не найдены"))
            return
        self.stdout.write(self.style.SUCCESS(f"🚀 Запускаем бота: {bot.name}"))
        self.stdout.write("💡 Бот теперь слушает сообщения...")
        self.stdout.write("📱 Напишите боту в Telegram команду /start")
        
        offset = 0
        while True:
            try:
                url = f"https://api.telegram.org/bot{bot.token}/getUpdates"
                payload = {
                    'offset': offset,
                    'timeout': 30,
                    'allowed_updates': ['message']
                }
                
                response = requests.post(url, json=payload, timeout=35)
                updates = response.json()
                
                if updates.get('ok') and updates['result']:
                    for update in updates['result']:
                        offset = update['update_id'] + 1
                        
                        if 'message' in update:
                            self.process_message(bot, update['message'])
                            
            except requests.exceptions.Timeout:
                # Таймаут - нормально, продолжаем
                continue
            except Exception as e:
                self.stdout.write(self.style.ERROR(f"❌ Ошибка: {e}"))
                time.sleep(5)

    def process_message(self, bot, message):
        """Обрабатывает входящие сообщения"""
        try:
            chat_id = message['chat']['id']
            user_id = message['from']['id']
            text = message.get('text', '')
            
            user_name = message['from'].get('first_name', 'Unknown')
            self.stdout.write(f"📨 {user_name}: {text}")
            
            # Сохраняем пользователя
            user, created = BotUser.objects.get_or_create(
                bot=bot,
                telegram_id=user_id,
                defaults={
                    'username': message['from'].get('username'),
                    'first_name': user_name,
                    'last_name': message['from'].get('last_name'),
                }
            )
            
            if not created:
                user.last_activity = timezone.now()
                user.save()
            else:
                send_lead_to_bitrix(user)
            
            # Обрабатываем команды
            if text.startswith('/start'):
                response_text = f"""
👋 Привет, {user_name}!

Я бот *{bot.name}* - система для управления контентом и рассылками.

✨ *Что я умею:*
• Создавать посты с текстом, фото и документами
• Добавлять кнопки с реакциями и ссылками  
• Защищать сообщения от пересылки
• Работать по сценариям

📋 *Доступные команды:*
/help - Показать справку
/status - Статус бота

🎛️ *Для управления:* перейдите в веб-интерфейс.
                """
                result = bot.send_message(chat_id=chat_id, text=response_text)
                self.stdout.write(self.style.SUCCESS("✅ Отправлен приветственный ответ"))
                
            elif text.startswith('/help'):
                help_text = """
📖 *Справка по боту Puzzlebot*

*Основные функции:*
• 📝 Создание постов разного типа (текст, фото, документы)
• 🔘 Кнопки с реакциями, ссылками и платежами
• 🛡️ Защита от пересылки сообщений
• 📊 Автоматические сценарии рассылок
• 👥 Управление пользователями

*Веб-интерфейс позволяет:*
- Создавать и редактировать посты
- Настраивать кнопки и сценарии
- Отправлять массовые рассылки
- Просматривать статистику

Напишите /start для начала работы!
                """
                bot.send_message(chat_id=chat_id, text=help_text)
                self.stdout.write(self.style.SUCCESS("✅ Отправлена справка"))
                
            elif text.startswith('/status'):
                bot_info = bot.get_bot_info()
                if bot_info.get('ok'):
                    status_text = f"""
✅ *Бот активен*

🤖 *Информация:*
• Имя: {bot_info['result']['first_name']}
• Username: @{bot_info['result']['username']}
• ID: {bot_info['result']['id']}
• Режим: Long Polling

📊 *Статистика:*
• Пользователей: {BotUser.objects.filter(bot=bot).count()}
• Сообщений: получено
                    """
                else:
                    status_text = "❌ Ошибка получения статуса бота"
                
                bot.send_message(chat_id=chat_id, text=status_text)
                self.stdout.write(self.style.SUCCESS("✅ Отправлен статус"))
                
            elif text.lower() in ['привет', 'hello', 'hi', 'start']:
                bot.send_message(chat_id=chat_id, text=f"👋 Привет, {user_name}! Используй /help для списка команд.")
                self.stdout.write(self.style.SUCCESS("✅ Ответ на приветствие"))
                
            else:
                bot.send_message(
                    chat_id=chat_id,
                    text=f"🤖 {user_name}, я бот для управления контентом.\nИспользуй /help для списка команд."
                )
                self.stdout.write(self.style.SUCCESS("✅ Ответ на обычное сообщение"))
        
        except Exception as e:
            self.stdout.write(self.style.ERROR(f"❌ Ошибка обработки: {e}"))