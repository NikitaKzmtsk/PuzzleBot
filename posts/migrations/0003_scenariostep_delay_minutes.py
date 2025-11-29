from django.db import migrations, models


def convert_hours_to_minutes(apps, schema_editor):
    ScenarioStep = apps.get_model('posts', 'ScenarioStep')
    for step in ScenarioStep.objects.all():
        if step.delay_minutes is not None:
            step.delay_minutes = step.delay_minutes * 60
            step.save(update_fields=['delay_minutes'])


def convert_minutes_to_hours(apps, schema_editor):
    ScenarioStep = apps.get_model('posts', 'ScenarioStep')
    for step in ScenarioStep.objects.all():
        if step.delay_minutes is not None:
            step.delay_minutes = step.delay_minutes // 60
            step.save(update_fields=['delay_minutes'])


class Migration(migrations.Migration):

    dependencies = [
        ('posts', '0002_scenariodelivery'),
    ]

    operations = [
        migrations.RenameField(
            model_name='scenariostep',
            old_name='delay_hours',
            new_name='delay_minutes',
        ),
        migrations.AlterField(
            model_name='scenariostep',
            name='delay_minutes',
            field=models.IntegerField(default=0, verbose_name='Задержка (минуты)'),
        ),
        migrations.RunPython(convert_hours_to_minutes, convert_minutes_to_hours),
    ]

