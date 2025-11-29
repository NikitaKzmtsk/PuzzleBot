import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('botmanager', '0001_initial'),
        ('posts', '0003_scenariostep_delay_minutes'),
    ]

    operations = [
        migrations.CreateModel(
            name='Reaction',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('created_at', models.DateTimeField(auto_now_add=True, verbose_name='Создано')),
                ('bot_user', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='reactions', to='botmanager.botuser', verbose_name='Пользователь бота')),
                ('button', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='reactions', to='posts.button', verbose_name='Кнопка')),
            ],
            options={
                'verbose_name': 'Реакция',
                'verbose_name_plural': 'Реакции',
            },
        ),
        migrations.AlterUniqueTogether(
            name='reaction',
            unique_together={('button', 'bot_user')},
        ),
    ]

