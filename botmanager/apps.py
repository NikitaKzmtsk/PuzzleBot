from django.apps import AppConfig
import os
import sys


class BotmanagerConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'botmanager'
    
    def ready(self):
        """Запускает polling для ботов при старте Django"""
        # Запускаем только для runserver, не для migrate/makemigrations
        if 'runserver' not in sys.argv:
            return
        
        # Избегаем двойного запуска при autoreload
        if os.environ.get('RUN_MAIN') != 'true':
            return
        
        # Запускаем polling в фоне
        from botmanager.bot_polling import polling_manager
        polling_manager.start_all_bots()
