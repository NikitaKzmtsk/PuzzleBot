from django.core.management.base import BaseCommand
from django.contrib.auth.models import User


class Command(BaseCommand):
    help = 'Создаёт администратора Vshreeed'

    def handle(self, *args, **options):
        username = 'Vshreeed'
        password = 'Vshreeed16062005'
        
        if User.objects.filter(username=username).exists():
            user = User.objects.get(username=username)
            user.set_password(password)
            user.is_staff = True
            user.is_superuser = True
            user.save()
            self.stdout.write(self.style.SUCCESS(f'✅ Пароль пользователя {username} обновлён'))
        else:
            User.objects.create_superuser(
                username=username,
                email='admin@puzzlebot.local',
                password=password
            )
            self.stdout.write(self.style.SUCCESS(f'✅ Администратор {username} создан'))
