from django.core.management.base import BaseCommand

from posts.services import process_due_deliveries


class Command(BaseCommand):
    help = 'Обрабатывает запланированные шаги сценариев и отправляет посты'

    def add_arguments(self, parser):
        parser.add_argument(
            '--limit',
            type=int,
            default=50,
            help='Максимальное количество отправок за один запуск',
        )

    def handle(self, *args, **options):
        limit = options['limit']

        def log(msg: str):
            self.stdout.write(msg)

        successes, failures = process_due_deliveries(limit=limit, log_fn=log)

        if successes == 0 and failures == 0:
            self.stdout.write(self.style.WARNING('📭 Нет запланированных отправок'))
        else:
            self.stdout.write(
                self.style.SUCCESS(
                    f'Готово! Отправлено {successes}, ошибок {failures}.',
                )
            )

