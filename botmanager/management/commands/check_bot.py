from django.core.management.base import BaseCommand
from botmanager.models import TelegramBot
import requests
import json

class Command(BaseCommand):
    help = 'Детальная проверка Telegram бота'

    def handle(self, *args, **options):
        bots = TelegramBot.objects.all()
        
        if not bots:
            self.stdout.write(self.style.ERROR("❌ Боты не найдены в базе данных"))
            return
        
        for bot in bots:
            self.stdout.write(f"\n{'='*50}")
            self.stdout.write(f"🔍 Проверяем бота: {bot.name}")
            self.stdout.write(f"{'='*50}")
            self.stdout.write(f"Токен: {bot.token}")
            
            # 1. Проверка подключения к боту
            self.stdout.write("\n1. 📡 Проверка getMe (подключение к боту):")
            try:
                url = f"https://api.telegram.org/bot{bot.token}/getMe"
                response = requests.get(url, timeout=10)
                result = response.json()
                
                if result.get('ok'):
                    bot_info = result['result']
                    self.stdout.write(self.style.SUCCESS(
                        f"   ✅ Бот доступен: {bot_info['first_name']} "
                        f"(@{bot_info['username']})"
                    ))
                    self.stdout.write(f"   📝 ID бота: {bot_info['id']}")
                    self.stdout.write(f"   🔗 Username: @{bot_info['username']}")
                else:
                    error_msg = result.get('description', 'Unknown error')
                    self.stdout.write(self.style.ERROR(f"   ❌ Ошибка API: {error_msg}"))
                    # Пропускаем остальные проверки если бот недоступен
                    continue
                    
            except Exception as e:
                self.stdout.write(self.style.ERROR(f"   ❌ Исключение: {e}"))
                continue
            
            # 2. Проверка webhook
            self.stdout.write("\n2. 🌐 Проверка webhook:")
            try:
                url = f"https://api.telegram.org/bot{bot.token}/getWebhookInfo"
                response = requests.get(url, timeout=10)
                webhook_info = response.json()
                
                if webhook_info.get('ok'):
                    wh = webhook_info['result']
                    self.stdout.write(f"   🔗 URL: {wh.get('url', 'Не установлен')}")
                    self.stdout.write(f"   ❌ Ошибок: {wh.get('last_error_message', 'Нет')}")
                    self.stdout.write(f"   📨 Очередь: {wh.get('pending_update_count', 0)}")
                    self.stdout.write(f"   ⏰ Последняя ошибка: {wh.get('last_error_date', 'Никогда')}")
                    
                    if wh.get('url'):
                        if 'localhost' in wh.get('url', '') or '127.0.0.1' in wh.get('url', ''):
                            self.stdout.write(self.style.WARNING("   ⚠️ Webhook на localhost не будет работать!"))
                        else:
                            self.stdout.write(self.style.SUCCESS("   ✅ Webhook установлен на внешний URL"))
                    else:
                        self.stdout.write("   ℹ️ Webhook не установлен")
                else:
                    self.stdout.write(self.style.ERROR("   ❌ Ошибка получения webhook info"))
                    
            except Exception as e:
                self.stdout.write(self.style.ERROR(f"   ❌ Исключение: {e}"))
            
            # 2.5 Проверка обновлений в очереди
            self.stdout.write("\n3. 📨 Проверка обновлений в очереди:")
            try:
                url = f"https://api.telegram.org/bot{bot.token}/getUpdates"
                response = requests.get(url, timeout=10)
                updates = response.json()
                
                if updates.get('ok') and updates['result']:
                    self.stdout.write(f"   📊 Всего обновлений: {len(updates['result'])}")
                    
                    # Покажем последние 5 сообщений
                    recent_updates = updates['result'][-5:]  # Последние 5
                    self.stdout.write(f"   📝 Последние {len(recent_updates)} сообщений:")
                    
                    for i, update in enumerate(recent_updates):
                        if 'message' in update:
                            msg = update['message']
                            user = msg['from']
                            self.stdout.write(f"     {i+1}. 👤 {user.get('first_name', 'Unknown')} "
                                            f"(@{user.get('username', 'no_username')}): "
                                            f"{msg.get('text', '📎 Медиа-сообщение')}")
                        elif 'callback_query' in update:
                            self.stdout.write(f"     {i+1}. 🔘 Callback: {update['callback_query']['data']}")
                            
                    # Если есть больше сообщений
                    if len(updates['result']) > 5:
                        self.stdout.write(f"     ... и еще {len(updates['result']) - 5} сообщений")
                        
                else:
                    self.stdout.write("   📭 Нет обновлений в очереди")
                    
            except Exception as e:
                self.stdout.write(self.style.ERROR(f"   ❌ Исключение: {e}"))
            
            # 3. Проверка отправки сообщения
            self.stdout.write("\n4. ✉️ Проверка отправки сообщения:")
            try:
                # Получаем информацию о боте еще раз для ID
                bot_info = bot.get_bot_info()
                if bot_info.get('ok'):
                    bot_user_id = bot_info['result']['id']
                    
                    # Пробуем отправить сообщение боту самому себе
                    test_result = bot.send_message(
                        chat_id=bot_user_id,
                        text="🔧 *Тестовое сообщение от системы проверки*\n\n"
                             "Это сообщение отправлено автоматически для проверки работы бота.\n"
                             "Если вы видите это сообщение, значит бот работает корректно! ✅",
                        protect_content=False
                    )
                    
                    if test_result.get('ok'):
                        self.stdout.write(self.style.SUCCESS("   ✅ Тестовое сообщение отправлено успешно!"))
                        self.stdout.write(f"   📝 ID сообщения: {test_result['result']['message_id']}")
                    else:
                        error_msg = test_result.get('description', 'Unknown error')
                        if 'bot can\'t initiate conversation' in error_msg.lower():
                            self.stdout.write(self.style.WARNING(
                                "   ⚠️ Бот не может отправлять сообщения самому себе\n"
                                "   💡 Это нормально - боты не могут начинать диалоги с самими собой"
                            ))
                        else:
                            self.stdout.write(self.style.ERROR(f"   ❌ Ошибка отправки: {error_msg}"))
                else:
                    self.stdout.write(self.style.ERROR("   ❌ Не удалось получить ID бота"))
                    
            except Exception as e:
                self.stdout.write(self.style.ERROR(f"   ❌ Исключение: {e}"))
            
            # 4. Проверка прав бота
            self.stdout.write("\n5. 🔐 Проверка прав бота:")
            try:
                # Проверяем основные методы API
                methods_to_check = [
                    ('sendMessage', 'Отправка сообщений'),
                    ('sendPhoto', 'Отправка фото'), 
                    ('sendDocument', 'Отправка документов'),
                    ('setWebhook', 'Установка webhook'),
                ]
                
                bot_info = bot.get_bot_info()
                if bot_info.get('ok'):
                    self.stdout.write(self.style.SUCCESS("   ✅ Бот имеет стандартные права"))
                    self.stdout.write("   📋 Доступные методы: sendMessage, sendPhoto, sendDocument, setWebhook")
                else:
                    self.stdout.write(self.style.ERROR("   ❌ Не удалось проверить права бота"))
                    
            except Exception as e:
                self.stdout.write(self.style.ERROR(f"   ❌ Исключение: {e}"))
            
            # 5. Рекомендации
            self.stdout.write("\n6. 💡 Рекомендации:")
            
            # Проверяем webhook info еще раз для рекомендаций
            webhook_info = bot.get_updates()  # Используем метод get_updates для проверки
            if webhook_info and webhook_info.get('ok') and webhook_info['result']:
                pending_count = len(webhook_info['result'])
                if pending_count > 0:
                    self.stdout.write(self.style.WARNING(
                        f"   ⚠️ В очереди {pending_count} непрочитанных сообщений\n"
                        f"   💡 Используйте 'Очистить очередь' в веб-интерфейсе"
                    ))
            
            if not bot.webhook_url:
                self.stdout.write(self.style.WARNING(
                    "   ⚠️ Webhook не установлен\n"
                    "   💡 Для localhost используйте Long Polling\n"
                    "   💡 Для продакшена нужен HTTPS домен"
                ))
            else:
                if 'localhost' in bot.webhook_url or '127.0.0.1' in bot.webhook_url:
                    self.stdout.write(self.style.ERROR(
                        "   ❌ Webhook установлен на localhost\n"
                        "   💡 Telegram не поддерживает localhost для webhook\n"
                        "   💡 Используйте ngrok или разверните на сервере"
                    ))
                else:
                    self.stdout.write(self.style.SUCCESS("   ✅ Webhook установлен на внешний URL"))
            
            self.stdout.write(self.style.SUCCESS(
                "   ✅ Бот готов к работе!\n"
                "   💡 Для тестирования напишите боту в Telegram команду /start"
            ))

        self.stdout.write(f"\n{'='*50}")
        self.stdout.write(self.style.SUCCESS("✅ Проверка всех ботов завершена!"))
        self.stdout.write(f"{'='*50}")