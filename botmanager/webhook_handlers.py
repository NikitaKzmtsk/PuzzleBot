import json
import logging
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from django.utils import timezone
from .models import TelegramBot, BotUser
from .crm import send_lead_to_bitrix
from posts.models import Button, Reaction, Payment
from .ai_responder import process_user_message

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
        
        # Обрабатываем разные типы обновлений
        if 'message' in update:
            message = update['message']
            # Проверяем успешный платёж
            if 'successful_payment' in message:
                handle_successful_payment(bot, message)
            else:
                handle_message(bot, message)
        elif 'callback_query' in update:
            handle_callback_query(bot, update['callback_query'])
        elif 'pre_checkout_query' in update:
            handle_pre_checkout_query(bot, update['pre_checkout_query'])
        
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
            logger.info(f"Пользователь {user.telegram_id} уже существует, CRM не вызывается")
        else:
            # Отправляем в CRM (не блокируем если ошибка)
            logger.info(f"Новый пользователь {user.telegram_id}, отправляем в CRM...")
            try:
                success, lead_id, message_text = send_lead_to_bitrix(user)
                if success:
                    logger.info(f"✅ CRM лид создан: ID={lead_id}")
                else:
                    logger.warning(f"❌ CRM ошибка: {message_text}")
            except Exception as crm_error:
                logger.error(f"CRM exception: {crm_error}", exc_info=True)
        
        # Обрабатываем команды
        if 'text' in message:
            text = message['text']
            
            if text.startswith('/'):
                handle_command(bot, chat_id, text, user)
            else:
                # Умный автоответчик
                response_text, matched_knowledge, source = process_user_message(bot, user, text)
                
                if response_text:
                    bot.send_message(chat_id=chat_id, text=response_text)
                else:
                    # Автоответчик выключен - заглушка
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
        
        # Обрабатываем платёжные кнопки
        elif data.startswith('payment_'):
            parts = data.split('_')
            if len(parts) >= 3:
                button_id = parts[2]
                try:
                    button = Button.objects.select_related('post__bot').get(pk=button_id)
                except Button.DoesNotExist:
                    bot.answer_callback_query(callback_id, text="Кнопка недоступна", show_alert=True)
                    return
                
                # Отправляем инвойс
                payload = f"btn_{button.id}_user_{bot_user.id}"
                description = button.payment_description or f"Оплата: {button.text}"
                
                result = bot.send_invoice(
                    chat_id=chat_id,
                    title=button.text,
                    description=description,
                    payload=payload,
                    currency=button.payment_currency,
                    amount=button.get_amount_for_telegram(),
                    button_text="💳 Оплатить"
                )
                
                if result.get('ok'):
                    bot.answer_callback_query(callback_id)
                else:
                    error = result.get('description', 'Ошибка создания счёта')
                    bot.answer_callback_query(callback_id, text=f"❌ {error}", show_alert=True)
                return
        
        # Для остальных callback
        bot.answer_callback_query(callback_id)
    
    except Exception as e:
        logger.error(f"Error handling callback: {str(e)}")


def handle_pre_checkout_query(bot, pre_checkout_query):
    """Обрабатывает pre_checkout_query (подтверждение перед оплатой)"""
    try:
        query_id = pre_checkout_query['id']
        user_id = pre_checkout_query['from']['id']
        payload = pre_checkout_query['invoice_payload']
        
        logger.info(f"Pre-checkout query: {payload} from user {user_id}")
        
        # Здесь можно добавить проверки (наличие товара, лимиты и т.д.)
        # Пока просто подтверждаем
        
        result = bot.answer_pre_checkout_query(query_id, ok=True)
        
        if not result.get('ok'):
            logger.error(f"Failed to answer pre_checkout_query: {result}")
    
    except Exception as e:
        logger.error(f"Error handling pre_checkout_query: {str(e)}")
        # Пытаемся отклонить платёж при ошибке
        try:
            bot.answer_pre_checkout_query(
                pre_checkout_query['id'], 
                ok=False, 
                error_message="Произошла ошибка. Попробуйте позже."
            )
        except:
            pass


def handle_successful_payment(bot, message):
    """Обрабатывает успешный платёж"""
    try:
        user_id = message['from']['id']
        chat_id = message['chat']['id']
        payment_info = message['successful_payment']
        
        # Получаем данные платежа
        currency = payment_info['currency']
        total_amount = payment_info['total_amount']
        payload = payment_info['invoice_payload']
        telegram_charge_id = payment_info.get('telegram_payment_charge_id', '')
        provider_charge_id = payment_info.get('provider_payment_charge_id', '')
        
        logger.info(f"Successful payment: {total_amount} {currency} from user {user_id}")
        
        # Находим пользователя
        bot_user = BotUser.objects.filter(bot=bot, telegram_id=user_id).first()
        
        # Парсим payload для получения button_id
        button = None
        if payload.startswith('btn_'):
            parts = payload.split('_')
            if len(parts) >= 2:
                try:
                    button = Button.objects.get(pk=parts[1])
                except Button.DoesNotExist:
                    pass
        
        # Сохраняем платёж
        if bot_user:
            Payment.objects.create(
                button=button,
                bot_user=bot_user,
                amount=total_amount / 100,  # Конвертируем из копеек
                currency=currency,
                telegram_payment_charge_id=telegram_charge_id,
                provider_payment_charge_id=provider_charge_id,
                invoice_payload=payload,
                status=Payment.Status.COMPLETED,
                completed_at=timezone.now()
            )
        
        # Отправляем подтверждение пользователю
        amount_display = total_amount / 100 if currency != 'XTR' else total_amount
        currency_symbol = {'RUB': '₽', 'USD': '$', 'EUR': '€', 'XTR': '⭐'}.get(currency, currency)
        
        bot.send_message(
            chat_id=chat_id,
            text=f"✅ Оплата успешно получена!\n\n"
                 f"💰 Сумма: {amount_display} {currency_symbol}\n"
                 f"🧾 ID: {telegram_charge_id[:20]}...\n\n"
                 f"Спасибо за покупку! 🎉"
        )
        
    except Exception as e:
        logger.error(f"Error handling successful payment: {str(e)}")