import django.db.models.deletion
import uuid

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('botmanager', '0001_initial'),
        ('posts', '0001_initial'),
    ]

    operations = [
        migrations.CreateModel(
            name='ScenarioDelivery',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('run_id', models.UUIDField(default=uuid.uuid4, editable=False, verbose_name='ID запуска')),
                ('scheduled_at', models.DateTimeField(verbose_name='Запланировано на')),
                ('sent_at', models.DateTimeField(blank=True, null=True, verbose_name='Отправлено')),
                ('status', models.CharField(choices=[('pending', 'В очереди'), ('sent', 'Отправлено'), ('failed', 'Ошибка')], default='pending', max_length=20, verbose_name='Статус')),
                ('error_message', models.TextField(blank=True, verbose_name='Сообщение об ошибке')),
                ('created_at', models.DateTimeField(auto_now_add=True, verbose_name='Создано')),
                ('updated_at', models.DateTimeField(auto_now=True, verbose_name='Обновлено')),
                ('bot_user', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='scenario_deliveries', to='botmanager.botuser', verbose_name='Пользователь бота')),
                ('scenario', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='deliveries', to='posts.scenario', verbose_name='Сценарий')),
                ('step', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='deliveries', to='posts.scenariostep', verbose_name='Шаг')),
            ],
            options={
                'verbose_name': 'Отправка сценария',
                'verbose_name_plural': 'Отправки сценариев',
                'ordering': ['scheduled_at'],
            },
        ),
        migrations.AddIndex(
            model_name='scenariodelivery',
            index=models.Index(fields=['status', 'scheduled_at'], name='posts_scene_status_d5ddd5_idx'),
        ),
        migrations.AddIndex(
            model_name='scenariodelivery',
            index=models.Index(fields=['run_id'], name='posts_scene_run_id_8930c4_idx'),
        ),
    ]

