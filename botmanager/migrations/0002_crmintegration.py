import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ('botmanager', '0001_initial'),
    ]

    operations = [
        migrations.CreateModel(
            name='CRMIntegration',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('crm_type', models.CharField(choices=[('bitrix24', 'Bitrix24')], default='bitrix24', max_length=50, verbose_name='Тип CRM')),
                ('name', models.CharField(default='Bitrix24', max_length=100, verbose_name='Название интеграции')),
                ('webhook_url', models.URLField(verbose_name='Webhook URL Bitrix24 (crm.lead.add)')),
                ('is_active', models.BooleanField(default=True, verbose_name='Активна')),
                ('last_synced_at', models.DateTimeField(blank=True, null=True, verbose_name='Последняя синхронизация')),
                ('created_at', models.DateTimeField(auto_now_add=True, verbose_name='Создано')),
                ('updated_at', models.DateTimeField(auto_now=True, verbose_name='Обновлено')),
                ('owner', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='crm_integrations', to=settings.AUTH_USER_MODEL, verbose_name='Владелец')),
            ],
            options={
                'verbose_name': 'CRM интеграция',
                'verbose_name_plural': 'CRM интеграции',
            },
        ),
    ]

