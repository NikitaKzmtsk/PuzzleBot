import csv
from datetime import timedelta
from pathlib import Path

from django.core.management.base import BaseCommand
from django.utils import timezone
from django.conf import settings

from botmanager.models import CRMIntegration, BotUser


class Command(BaseCommand):
    help = 'Ежедневный экспорт пользователей бота для CRM'

    def add_arguments(self, parser):
        parser.add_argument(
            '--days',
            type=int,
            default=1,
            help='За сколько дней экспортировать данные',
        )

    def handle(self, *args, **options):
        days = options['days']
        since = timezone.now() - timedelta(days=days)

        export_dir = Path(settings.BASE_DIR) / 'media' / 'crm_exports'
        export_dir.mkdir(parents=True, exist_ok=True)
        filename = export_dir / f'leads_{timezone.now():%Y%m%d_%H%M%S}.csv'

        integrations = CRMIntegration.objects.filter(is_active=True)
        owners = [integration.owner for integration in integrations]

        users = BotUser.objects.filter(bot__owner__in=owners, created_at__gte=since).select_related('bot', 'bot__owner')

        with open(filename, 'w', newline='', encoding='utf-8') as csvfile:
            writer = csv.writer(csvfile)
            writer.writerow(['Bot', 'Owner', 'Telegram ID', 'Username', 'First Name', 'Last Name', 'Created At'])
            for user in users:
                writer.writerow([
                    user.bot.name,
                    user.bot.owner.username,
                    user.telegram_id,
                    user.username or '',
                    user.first_name or '',
                    user.last_name or '',
                    user.created_at.isoformat(),
                ])

        self.stdout.write(self.style.SUCCESS(f'Экспортировано {users.count()} записей в {filename}'))

