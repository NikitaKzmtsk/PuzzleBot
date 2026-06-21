# Generated migration for statistics models

from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion
import django.utils.timezone


class Migration(migrations.Migration):

    initial = False

    dependencies = [
        ('botmanager', '0004_telegrambot_payment_provider_token'),
    ]

    operations = [
        migrations.CreateModel(
            name='DailyStatistics',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('date', models.DateField(verbose_name='Дата')),
                ('new_users', models.IntegerField(default=0, verbose_name='Новых подписчиков')),
                ('total_users', models.IntegerField(default=0, verbose_name='Всего подписчиков')),
                ('total_reactions', models.IntegerField(default=0, verbose_name='Всего реакций')),
                ('total_payments', models.IntegerField(default=0, verbose_name='Количество платежей')),
                ('total_revenue', models.DecimalField(decimal_places=2, default=0, max_digits=12, verbose_name='Доход')),
                ('messages_sent', models.IntegerField(default=0, verbose_name='Отправлено сообщений')),
                ('created_at', models.DateTimeField(auto_now_add=True, verbose_name='Создано')),
                ('updated_at', models.DateTimeField(auto_now=True, verbose_name='Обновлено')),
                ('bot', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='daily_stats', to='botmanager.telegrambot', verbose_name='Бот')),
            ],
            options={
                'verbose_name': 'Ежедневная статистика',
                'verbose_name_plural': 'Ежедневная статистика',
                'ordering': ['-date'],
            },
        ),
        migrations.CreateModel(
            name='UserActivity',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('activity_type', models.CharField(choices=[('subscription', 'Подписка'), ('unsubscription', 'Отписка'), ('reaction', 'Реакция'), ('payment', 'Платёж'), ('message_sent', 'Сообщение отправлено'), ('message_received', 'Сообщение получено'), ('button_click', 'Клик по кнопке')], max_length=20, verbose_name='Тип активности')),
                ('metadata', models.JSONField(blank=True, default=dict, verbose_name='Метаданные')),
                ('post_id', models.IntegerField(blank=True, null=True, verbose_name='ID поста')),
                ('amount', models.DecimalField(blank=True, decimal_places=2, max_digits=10, null=True, verbose_name='Сумма')),
                ('currency', models.CharField(blank=True, max_length=3, null=True, verbose_name='Валюта')),
                ('created_at', models.DateTimeField(auto_now_add=True, verbose_name='Дата')),
                ('bot', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='activities', to='botmanager.telegrambot', verbose_name='Бот')),
                ('bot_user', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='activities', to='botmanager.botuser', verbose_name='Пользователь')),
            ],
            options={
                'verbose_name': 'Активность пользователя',
                'verbose_name_plural': 'Активности пользователей',
                'ordering': ['-created_at'],
            },
        ),
        migrations.AddIndex(
            model_name='useractivity',
            index=models.Index(fields=['bot', 'created_at'], name='botmanager_useractivity_bot_created_idx'),
        ),
        migrations.AddIndex(
            model_name='useractivity',
            index=models.Index(fields=['bot_user', 'created_at'], name='botmanager_useractivity_user_created_idx'),
        ),
        migrations.AddIndex(
            model_name='useractivity',
            index=models.Index(fields=['activity_type', 'created_at'], name='botmanager_useractivity_type_created_idx'),
        ),
        migrations.AlterUniqueTogether(
            name='dailystatistics',
            unique_together={('bot', 'date')},
        ),
    ]
