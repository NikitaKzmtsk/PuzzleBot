import json
import logging
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from .models import TelegramBot, BotUser
from .crm import send_lead_to_bitrix
from posts.models import Button, Reaction

logger = logging.getLogger(__name__)

@csrf_exempt
@require_POST
def telegram_webhook(request, bot_token):
    """Обработчик webhook для Telegram бота"""
    try:
        # Находим бота по токену
        bot = TelegramBot.objects.get(token=bot_token)
        
        # Парсим данные от Telegram
        update = json.loads(request.body)
        logger.info(f"Received update: {update}")
        
        # Обрабатываем сообщение
        if 'message' in update:
            handle_message(bot, update['message'])
        elif 'callback_query' in update:
            handle_callback_query(bot, update['callback_query'])
        
        return JsonResponse({'status': 'ok'})
    
    except TelegramBot.DoesNotExist:
        logger.error(f"Bot with token {bot_token} not found")
        return JsonResponse({'error': 'Bot not found'}, status=404)
    except Exception as e:
        logger.error(f"Webhook error: {str(e)}")
        return JsonResponse({'error': str(e)}, status=500)


def handle_message(bot, message):
    """Обрабатывает входящие сообщения"""
    try:
        chat_id = message['chat']['id']
        user_id = message['from']['id']
        
        # Сохраняем/обновляем пользователя
        user, created = BotUser.objects.get_or_create(
            bot=bot,
            telegram_id=user_id,
            defaults={
                'username': message['from'].get('username'),
                'first_name': message['from'].get('first_name'),
                'last_name': message['from'].get('last_name'),
            }
        )
        
        if not created:
            # Обновляем данные пользователя
            user.username = message['from'].get('username')
            user.first_name = message['from'].get('first_name')
            user.last_name = message['from'].get('last_name')
            user.save()
        else:
            send_lead_to_bitrix(user)
        
        # Обрабатываем команды
        if 'text' in message:
            text = message['text']
            
            if text.startswith('/'):
                handle_command(bot, chat_id, text, user)
            else:
                # Ответ на обычное сообщение
                bot.send_message(
                    chat_id=chat_id,
                    text="🤖 Я бот для рассылки сообщений. Используйте команды для управления."
                )
    
    except Exception as e:
        logger.error(f"Error handling message: {str(e)}")


def handle_command(bot, chat_id, command, user):
    """Обрабатывает команды бота"""
    if command == '/start':
        welcome_text = f"""
👋 Привет, {user.first_name or 'друг'}!

Я бот {bot.name}. Я помогаю управлять рассылками и контентом.

Доступные команды:
/help - Показать справку
/status - Статус бота

Для управления контентом перейдите в веб-интерфейс.
        """
        bot.send_message(chat_id=chat_id, text=welcome_text)
    
    elif command == '/help':
        help_text = """
📖 Справка по боту:

Это автоматизированная система для управления контентом и рассылками.

Основные функции:
• Создание постов с разным типом контента
• Кнопки с реакциями и ссылками
• Защита от пересылки
• Автоматические сценарии

Для полного управления используйте веб-интерфейс.
        """
        bot.send_message(chat_id=chat_id, text=help_text)
    
    elif command == '/status':
        bot_info = bot.get_bot_info()
        if bot_info.get('ok'):
            status_text = f"""
✅ Бот активен
🤖 Имя: {bot_info['result']['first_name']}
📝 Username: @{bot_info['result']['username']}
🔗 ID: {bot_info['result']['id']}
            """
        else:
            status_text = "❌ Ошибка получения статуса бота"
        
        bot.send_message(chat_id=chat_id, text=status_text)
    
    else:
        bot.send_message(
            chat_id=chat_id,
            text="❌ Неизвестная команда. Используйте /help для справки."
        )


def handle_callback_query(bot, callback_query):
    """Обрабатывает callback от inline кнопок"""
    try:
        chat_id = callback_query['message']['chat']['id']
        message_id = callback_query['message']['message_id']
        data = callback_query['data']
        user_payload = callback_query['from']
        user_id = user_payload['id']
        callback_id = callback_query['id']
        
        bot_user, _ = BotUser.objects.get_or_create(
            bot=bot,
            telegram_id=user_id,
            defaults={
                'username': user_payload.get('username'),
                'first_name': user_payload.get('first_name'),
                'last_name': user_payload.get('last_name'),
            }
        )
        
        # Обрабатываем реакции
        if data.startswith('reaction_'):
            parts = data.split('_')
            if len(parts) >= 3:
                button_id = parts[2]
                try:
                    button = Button.objects.select_related('post').get(pk=button_id)
                except Button.DoesNotExist:
                    bot.answer_callback_query(callback_id, text="Кнопка недоступна", show_alert=True)
                    return
                
                reaction, created = Reaction.objects.get_or_create(
                    button=button,
                    bot_user=bot_user
                )
                
                if created:
                    reply_markup = bot.build_inline_keyboard(button.post)
                    if reply_markup:
                        bot.edit_message_reply_markup(chat_id, message_id, reply_markup)
                    bot.answer_callback_query(callback_id, text="Реакция учтена ✅")
                else:
                    bot.answer_callback_query(callback_id, text="Вы уже реагировали на эту кнопку", show_alert=True)
                return
        
        # Для остальных callback
        bot.answer_callback_query(callback_id)
    
    except Exception as e:
        logger.error(f"Error handling callback: {str(e)}")