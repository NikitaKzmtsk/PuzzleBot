"""
Команда для перезапуска бота без перезапуска Django сервера
"""
from django.core.management.base import BaseCommand
from botmanager.models import TelegramBot
from botmanager.bot_polling import polling_manager


class Command(BaseCommand):
    help = 'Перезапускает бота без перезапуска Django сервера'

    def add_arguments(self, parser):
        parser.add_argument(
            '--bot-id',
            type=int,
            help='ID бота для перезапуска (если не указан - перезапускаются все)',
        )

    def handle(self, *args, **options):
        bot_id = options.get('bot_id')
        
        if bot_id:
            try:
                bot = TelegramBot.objects.get(pk=bot_id, is_active=True)
                self.stdout.write(f'Перезапуск бота {bot.name} (ID: {bot_id})...')
                polling_manager.restart_bot(bot)
                self.stdout.write(self.style.SUCCESS(f'✅ Бот {bot.name} перезапущен'))
            except TelegramBot.DoesNotExist:
                self.stdout.write(self.style.ERROR(f'❌ Бот с ID {bot_id} не найден или неактивен'))
        else:
            self.stdout.write('Остановка всех ботов...')
            polling_manager.stop_all_bots()
            
            self.stdout.write('Запуск всех активных ботов...')
            polling_manager.start_all_bots()
            
            status = polling_manager.get_status()
            if status:
                self.stdout.write(self.style.SUCCESS(f'✅ Запущено ботов: {len(status)}'))
                for bot_id, info in status.items():
                    self.stdout.write(f"  - Bot ID {bot_id}: {'работает' if info['running'] else 'остановлен'}")
            else:
                self.stdout.write(self.style.WARNING('⚠️ Нет запущенных ботов'))
