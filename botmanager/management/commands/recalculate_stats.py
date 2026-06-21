"""
Django management command для пересчёта статистики ботов
"""
from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from botmanager.models import TelegramBot
from botmanager.analytics import recalculate_daily_statistics


class Command(BaseCommand):
    help = 'Пересчитывает ежедневную статистику для всех ботов или конкретного бота'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--bot-id',
            type=int,
            help='ID бота для пересчёта (если не указан, пересчитываются все боты)',
        )
        parser.add_argument(
            '--days',
            type=int,
            default=30,
            help='Количество дней для пересчёта (по умолчанию 30)',
        )
        parser.add_argument(
            '--user',
            type=str,
            help='Username пользователя (пересчитать только его боты)',
        )
    
    def handle(self, *args, **options):
        bot_id = options.get('bot_id')
        days = options.get('days')
        username = options.get('user')
        
        if bot_id:
            # Пересчитываем конкретного бота
            try:
                bot = TelegramBot.objects.get(pk=bot_id)
                self.stdout.write(f"Пересчёт статистики для бота '{bot.name}' за {days} дней...")
                recalculate_daily_statistics(bot, days_back=days)
                self.stdout.write(self.style.SUCCESS(f"✅ Статистика для бота '{bot.name}' пересчитана"))
            except TelegramBot.DoesNotExist:
                self.stdout.write(self.style.ERROR(f"❌ Бот с ID {bot_id} не найден"))
        
        elif username:
            # Пересчитываем боты конкретного пользователя
            try:
                user = User.objects.get(username=username)
                bots = TelegramBot.objects.filter(owner=user)
                self.stdout.write(f"Пересчёт статистики для {bots.count()} ботов пользователя '{username}'...")
                
                for bot in bots:
                    recalculate_daily_statistics(bot, days_back=days)
                    self.stdout.write(f"  ✅ {bot.name}")
                
                self.stdout.write(self.style.SUCCESS(f"✅ Готово! Обработано {bots.count()} ботов"))
            except User.DoesNotExist:
                self.stdout.write(self.style.ERROR(f"❌ Пользователь '{username}' не найден"))
        
        else:
            # Пересчитываем всех ботов
            bots = TelegramBot.objects.all()
            self.stdout.write(f"Пересчёт статистики для {bots.count()} ботов за {days} дней...")
            
            for bot in bots:
                recalculate_daily_statistics(bot, days_back=days)
                self.stdout.write(f"  ✅ {bot.name}")
            
            self.stdout.write(self.style.SUCCESS(f"✅ Готово! Обработано {bots.count()} ботов"))
