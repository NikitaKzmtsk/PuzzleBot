from django.core.management.base import BaseCommand
from botmanager.models import TelegramBot

class Command(BaseCommand):
    help = 'Тестирует подключение Telegram ботов'

    def handle(self, *args, **options):
        bots = TelegramBot.objects.all()
        
        if not bots:
            self.stdout.write(self.style.WARNING("❌ Боты не найдены. Создайте бота в админ-панели."))
            return
        
        for bot in bots:
            self.stdout.write(f"\nТестируем бота: {bot.name}")
            
            # Проверяем информацию о боте
            bot_info = bot.get_bot_info()
            if bot_info.get('ok'):
                self.stdout.write(
                    self.style.SUCCESS(
                        f"✅ Бот активен: {bot_info['result']['first_name']} "
                        f"(@{bot_info['result']['username']})"
                    )
                )
                
                # Проверяем webhook
                if bot.webhook_url:
                    self.stdout.write(f"🌐 Webhook: {bot.webhook_url}")
                else:
                    self.stdout.write(self.style.WARNING("⚠️ Webhook не установлен"))
                    
            else:
                self.stdout.write(
                    self.style.ERROR(
                        f"❌ Ошибка подключения: {bot_info.get('error', 'Unknown error')}"
                    )
                )