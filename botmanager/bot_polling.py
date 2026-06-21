"""
Модуль для запуска Telegram ботов в режиме long polling
внутри Django приложения (в фоновых потоках).
"""
import threading
import time
import logging
import requests
import re
import html
from django.utils import timezone

logger = logging.getLogger(__name__)


def sanitize_html_for_telegram(text):
    """
    Очищает HTML для безопасной отправки в Telegram.
    Telegram поддерживает только определенные теги: b, i, u, s, code, pre, a
    """
    if not text:
        return text
    
    # Разрешенные теги в Telegram
    allowed_tags = ['b', 'i', 'u', 's', 'code', 'pre', 'a', 'strong', 'em']
    
    # Заменяем неподдерживаемые теги на разрешенные или удаляем
    text = re.sub(r'<ul>', '\n', text)
    text = re.sub(r'</ul>', '\n', text)
    text = re.sub(r'<li>', '• ', text)
    text = re.sub(r'</li>', '\n', text)
    text = re.sub(r'<br\s*/?>', '\n', text)
    text = re.sub(r'<p>', '\n', text)
    text = re.sub(r'</p>', '\n', text)
    text = re.sub(r'<strong>', '<b>', text)
    text = re.sub(r'</strong>', '</b>', text)
    text = re.sub(r'<em>', '<i>', text)
    text = re.sub(r'</em>', '</i>', text)
    
    # Удаляем все остальные неподдерживаемые теги
    text = re.sub(r'<(?!/?(?:' + '|'.join(allowed_tags) + r')\b)[^>]+>', '', text)
    
    # Убираем множественные переносы строк
    text = re.sub(r'\n{3,}', '\n\n', text)
    
    return text.strip()


class BotPollingManager:
    """Менеджер для управления polling потоками ботов"""
    
    _instance = None
    _lock = threading.Lock()
    
    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
        self._initialized = True
        self._threads = {}  # bot_id -> thread
        self._stop_events = {}  # bot_id -> Event
        self._running = False
    
    def start_all_bots(self):
        """Запускает polling для всех активных ботов"""
        if self._running:
            return
        
        self._running = True
        
        # Импортируем здесь, чтобы избежать circular import
        from botmanager.models import TelegramBot
        
        bots = TelegramBot.objects.filter(is_active=True)
        for bot in bots:
            self.start_bot(bot)
        
        logger.info(f"🚀 Запущено {len(self._threads)} ботов в режиме long polling")
    
    def start_bot(self, bot):
        """Запускает polling для конкретного бота"""
        if bot.id in self._threads and self._threads[bot.id].is_alive():
            logger.info(f"Бот {bot.name} уже запущен")
            return
        
        stop_event = threading.Event()
        self._stop_events[bot.id] = stop_event
        
        thread = threading.Thread(
            target=self._polling_loop,
            args=(bot.id, bot.token, stop_event),
            daemon=True,
            name=f"bot-polling-{bot.id}"
        )
        thread.start()
        self._threads[bot.id] = thread
        
        logger.info(f"✅ Бот {bot.name} запущен (ID: {bot.id})")
    
    def stop_bot(self, bot_id):
        """Останавливает polling для конкретного бота"""
        if bot_id in self._stop_events:
            self._stop_events[bot_id].set()
            logger.info(f"🛑 Бот ID:{bot_id} остановлен")
    
    def stop_all_bots(self):
        """Останавливает все боты"""
        for bot_id in list(self._stop_events.keys()):
            self.stop_bot(bot_id)
        self._running = False
        logger.info("🛑 Все боты остановлены")
    
    def restart_bot(self, bot):
        """Перезапускает бота"""
        self.stop_bot(bot.id)
        time.sleep(1)
        self.start_bot(bot)
    
    def get_status(self):
        """Возвращает статус всех ботов"""
        status = {}
        for bot_id, thread in self._threads.items():
            status[bot_id] = {
                'running': thread.is_alive(),
                'thread_name': thread.name
            }
        return status
    
    def _polling_loop(self, bot_id, token, stop_event):
        """Основной цикл polling для бота"""
        offset = 0
        
        while not stop_event.is_set():
            try:
                url = f"https://api.telegram.org/bot{token}/getUpdates"
                payload = {
                    'offset': offset,
                    'timeout': 30,
                    'allowed_updates': ['message', 'callback_query', 'pre_checkout_query']
                }
                
                response = requests.post(url, json=payload, timeout=35)
                updates = response.json()
                
                if updates.get('ok') and updates['result']:
                    for update in updates['result']:
                        offset = update['update_id'] + 1
                        self._process_update(bot_id, update)
                        
            except requests.exceptions.Timeout:
                continue
            except requests.exceptions.ConnectionError:
                logger.warning(f"Бот {bot_id}: ошибка подключения, повтор через 5 сек")
                time.sleep(5)
            except Exception as e:
                logger.error(f"Бот {bot_id}: ошибка {e}")
                time.sleep(5)
        
        logger.info(f"Polling для бота {bot_id} завершён")
    
    def _process_update(self, bot_id, update):
        """Обрабатывает входящее обновление"""
        try:
            # Импортируем здесь для избежания circular import
            from botmanager.models import TelegramBot, BotUser
            from botmanager.crm import send_lead_to_bitrix
            from posts.models import Button, Reaction, Payment
            
            bot = TelegramBot.objects.get(pk=bot_id)
            
            if 'message' in update:
                msg = update['message']
                if 'successful_payment' in msg:
                    self._process_successful_payment(bot, msg)
                else:
                    self._process_message(bot, msg)
            elif 'callback_query' in update:
                self._process_callback(bot, update['callback_query'])
            elif 'pre_checkout_query' in update:
                self._process_pre_checkout(bot, update['pre_checkout_query'])
                
        except TelegramBot.DoesNotExist:
            logger.error(f"Бот с ID {bot_id} не найден")
        except Exception as e:
            logger.error(f"Ошибка обработки update для бота {bot_id}: {e}", exc_info=True)
    
    def _get_or_create_user(self, bot, user_data):
        """Получает или создаёт пользователя"""
        from botmanager.models import BotUser
        from botmanager.crm import send_lead_to_bitrix
        from botmanager.analytics import record_user_subscription
        
        user, created = BotUser.objects.get_or_create(
            bot=bot,
            telegram_id=user_data['id'],
            defaults={
                'username': user_data.get('username'),
                'first_name': user_data.get('first_name', ''),
                'last_name': user_data.get('last_name', ''),
            }
        )
        
        if not created:
            user.last_activity = timezone.now()
            user.save(update_fields=['last_activity'])
            logger.info(f"[POLLING] Пользователь {user.telegram_id} уже существует")
        else:
            logger.info(f"[POLLING] Новый пользователь {user.telegram_id}, отправляем в CRM...")
            # Записываем статистику подписки
            record_user_subscription(user)
            try:
                success, lead_id, message_text = send_lead_to_bitrix(user)
                if success:
                    logger.info(f"[POLLING] ✅ CRM лид создан: ID={lead_id}")
                else:
                    logger.warning(f"[POLLING] ❌ CRM ошибка: {message_text}")
            except Exception as e:
                logger.error(f"[POLLING] CRM exception: {e}", exc_info=True)
        
        return user, created
    
    def _process_message(self, bot, message):
        """Обрабатывает входящие сообщения"""
        chat_id = None
        try:
            chat_id = message['chat']['id']
            text = message.get('text', '')
            user_data = message['from']
            name = user_data.get('first_name', 'друг')
            
            logger.info(f"💬 {bot.name}: {name} написал: {text[:50]}")
            
            user, created = self._get_or_create_user(bot, user_data)
            
            if text == '/start':
                self._cmd_start(bot, chat_id, name)
            elif text == '/help':
                self._cmd_help(bot, chat_id)
            elif text == '/status':
                self._cmd_status(bot, chat_id)
            elif text.startswith('/'):
                bot.send_message(chat_id, "❓ Неизвестная команда. Напиши /help")
            else:
                # Используем AI-ответчик для обычных сообщений
                self._process_ai_response(bot, user, chat_id, text)
                
        except Exception as e:
            logger.error(f"Ошибка обработки сообщения: {e}", exc_info=True)
            # Пытаемся отправить сообщение об ошибке пользователю
            if chat_id:
                try:
                    bot.send_message(chat_id, "Произошла ошибка при обработке сообщения. Попробуйте позже.")
                except:
                    pass
    
    def _cmd_start(self, bot, chat_id, name):
        """Команда /start"""
        text = f"""Привет, {name}! 👋

Я бот <b>{bot.name}</b>.

<b>Что я умею:</b>
• Отправлять посты с фото, видео и документами
• Кнопки с реакциями и ссылками
• Принимать платежи
• Автоматические рассылки по сценариям

<b>Команды:</b>
/help — справка
/status — статус бота"""
        
        bot.send_message(chat_id, text)
    
    def _cmd_help(self, bot, chat_id):
        """Команда /help"""
        text = """<b>📖 Справка</b>

<b>Команды:</b>
/start — начать работу
/help — эта справка
/status — статус бота

<b>Возможности:</b>
• 📝 Посты с текстом, фото, видео
• 🔘 Интерактивные кнопки
• 💳 Приём платежей
• 📊 Автоматические сценарии

Управление через веб-интерфейс."""
        
        bot.send_message(chat_id, text)
    
    def _cmd_status(self, bot, chat_id):
        """Команда /status"""
        from botmanager.models import BotUser
        
        info = bot.get_bot_info()
        users = BotUser.objects.filter(bot=bot).count()
        
        if info.get('ok'):
            data = info['result']
            text = f"""<b>✅ Бот работает</b>

<b>Информация:</b>
• Имя: {data['first_name']}
• Username: @{data['username']}
• ID: {data['id']}

<b>Статистика:</b>
• Пользователей: {users}
• Режим: Long Polling (встроенный)"""
        else:
            text = "❌ Ошибка получения статуса"
        
        bot.send_message(chat_id, text)
    
    def _process_callback(self, bot, callback):
        """Обрабатывает нажатия на кнопки"""
        try:
            callback_id = callback['id']
            chat_id = callback['message']['chat']['id']
            message_id = callback['message']['message_id']
            data = callback['data']
            user_data = callback['from']
            
            logger.info(f"🔘 {bot.name}: Callback {data}")
            
            bot_user, _ = self._get_or_create_user(bot, user_data)
            
            if data.startswith('reaction_'):
                self._handle_reaction(bot, callback_id, chat_id, message_id, data, bot_user)
            elif data.startswith('payment_'):
                self._handle_payment_button(bot, callback_id, chat_id, data, bot_user)
            else:
                bot.answer_callback_query(callback_id)
                
        except Exception as e:
            logger.error(f"Ошибка callback: {e}")
    
    def _handle_reaction(self, bot, callback_id, chat_id, message_id, data, bot_user):
        """Обрабатывает реакции"""
        from posts.models import Button, Reaction
        from botmanager.analytics import record_reaction
        
        parts = data.split('_')
        if len(parts) < 3:
            bot.answer_callback_query(callback_id, "Ошибка", show_alert=True)
            return
        
        button_id = parts[2]
        
        try:
            button = Button.objects.select_related('post').get(pk=button_id)
        except Button.DoesNotExist:
            bot.answer_callback_query(callback_id, "Кнопка не найдена", show_alert=True)
            return
        
        reaction, created = Reaction.objects.get_or_create(
            button=button,
            bot_user=bot_user
        )
        
        if created:
            # Записываем статистику реакции
            record_reaction(bot_user, button)
            reply_markup = bot.build_inline_keyboard(button.post)
            if reply_markup:
                bot.edit_message_reply_markup(chat_id, message_id, reply_markup)
            bot.answer_callback_query(callback_id, "✅ Голос учтён!")
        else:
            bot.answer_callback_query(callback_id, "Вы уже голосовали", show_alert=True)
    
    def _handle_payment_button(self, bot, callback_id, chat_id, data, bot_user):
        """Обрабатывает нажатие на платёжную кнопку"""
        from posts.models import Button
        
        parts = data.split('_')
        if len(parts) < 3:
            bot.answer_callback_query(callback_id, "Ошибка", show_alert=True)
            return
        
        button_id = parts[2]
        
        try:
            button = Button.objects.get(pk=button_id)
        except Button.DoesNotExist:
            bot.answer_callback_query(callback_id, "Кнопка не найдена", show_alert=True)
            return
        
        payload = f"btn_{button.id}_user_{bot_user.id}"
        description = button.payment_description or f"Оплата: {button.text}"
        
        result = bot.send_invoice(
            chat_id=chat_id,
            title=button.text,
            description=description,
            payload=payload,
            currency=button.payment_currency,
            amount=button.get_amount_for_telegram(),
        )
        
        if result.get('ok'):
            bot.answer_callback_query(callback_id)
        else:
            error = result.get('description', 'Ошибка')
            bot.answer_callback_query(callback_id, f"❌ {error}", show_alert=True)
    
    def _process_pre_checkout(self, bot, query):
        """Подтверждает платёж перед оплатой"""
        try:
            query_id = query['id']
            bot.answer_pre_checkout_query(query_id, ok=True)
            logger.info(f"💰 {bot.name}: Pre-checkout подтверждён")
        except Exception as e:
            logger.error(f"Ошибка pre-checkout: {e}")
    
    def _process_ai_response(self, bot, bot_user, chat_id, text):
        """Обрабатывает обычные сообщения с помощью AI-ответчика"""
        try:
            from botmanager.ai_responder import process_user_message
            from botmanager.analytics import record_message_sent
            
            logger.info(f"🤖 {bot.name}: Обработка AI-ответа для пользователя {bot_user.telegram_id}")
            
            # Получаем ответ от AI-ответчика
            response_text, matched_knowledge, source = process_user_message(bot, bot_user, text)
            
            logger.info(f"🤖 {bot.name}: Получен ответ от AI: {response_text[:100] if response_text else 'None'}...")
            logger.info(f"🤖 {bot.name}: Источник: {source}")
            
            if response_text:
                # Очищаем HTML для Telegram
                sanitized_text = sanitize_html_for_telegram(response_text)
                
                # Отправляем ответ пользователю
                logger.info(f"🤖 {bot.name}: Отправка ответа в chat_id={chat_id}")
                result = bot.send_message(chat_id, sanitized_text)
                
                # Проверяем результат отправки
                if result.get('ok'):
                    logger.info(f"✅ {bot.name}: AI ответ успешно отправлен (источник: {source})")
                    # Записываем статистику отправки
                    record_message_sent(bot, count=1)
                else:
                    error_desc = result.get('description', 'Unknown error')
                    logger.error(f"❌ {bot.name}: Ошибка отправки в Telegram: {error_desc}")
                    logger.error(f"❌ {bot.name}: Полный ответ API: {result}")
                    
                    # Если ошибка связана с HTML, пробуем отправить без форматирования
                    if 'parse' in error_desc.lower() or 'html' in error_desc.lower() or 'entities' in error_desc.lower():
                        logger.warning(f"⚠️ {bot.name}: Ошибка парсинга HTML, отправляем без форматирования")
                        # Удаляем все HTML теги
                        plain_text = re.sub(r'<[^>]+>', '', response_text)
                        plain_text = html.unescape(plain_text)
                        result2 = bot.send_message(chat_id, plain_text)
                        if result2.get('ok'):
                            logger.info(f"✅ {bot.name}: Ответ отправлен без HTML форматирования")
                            # Записываем статистику отправки
                            record_message_sent(bot, count=1)
                        else:
                            logger.error(f"❌ {bot.name}: Не удалось отправить даже без HTML: {result2}")
            else:
                # Если AI не ответил, отправляем дефолтное сообщение
                logger.warning(f"🤖 {bot.name}: AI не вернул ответ, отправляем дефолтный")
                result = bot.send_message(chat_id, f"👋 {bot_user.first_name or 'друг'}, используй /help для списка команд")
                if result.get('ok'):
                    record_message_sent(bot, count=1)
                
        except Exception as e:
            logger.error(f"Ошибка обработки AI-ответа: {e}", exc_info=True)
            # В случае ошибки отправляем дефолтное сообщение
            try:
                result = bot.send_message(chat_id, f"👋 {bot_user.first_name or 'друг'}, используй /help для списка команд")
                if result.get('ok'):
                    record_message_sent(bot, count=1)
            except Exception as e2:
                logger.error(f"Ошибка отправки дефолтного сообщения: {e2}", exc_info=True)
    
    def _process_successful_payment(self, bot, message):
        """Обрабатывает успешный платёж"""
        from posts.models import Button, Payment
        from botmanager.analytics import record_payment
        
        try:
            chat_id = message['chat']['id']
            user_data = message['from']
            payment = message['successful_payment']
            
            currency = payment['currency']
            amount = payment['total_amount']
            payload = payment['invoice_payload']
            charge_id = payment.get('telegram_payment_charge_id', '')
            provider_id = payment.get('provider_payment_charge_id', '')
            
            logger.info(f"💵 {bot.name}: Платёж {amount} {currency}")
            
            bot_user, _ = self._get_or_create_user(bot, user_data)
            
            button = None
            if payload.startswith('btn_'):
                parts = payload.split('_')
                if len(parts) >= 2:
                    try:
                        button = Button.objects.get(pk=parts[1])
                    except Button.DoesNotExist:
                        pass
            
            # Вычисляем реальную сумму
            display_amount = amount / 100 if currency != 'XTR' else amount
            
            Payment.objects.create(
                button=button,
                bot_user=bot_user,
                amount=display_amount,
                currency=currency,
                telegram_payment_charge_id=charge_id,
                provider_payment_charge_id=provider_id,
                invoice_payload=payload,
                status=Payment.Status.COMPLETED,
                completed_at=timezone.now()
            )
            
            # Записываем статистику платежа
            record_payment(bot_user, display_amount, currency)
            
            symbols = {'RUB': '₽', 'USD': '$', 'EUR': '€', 'XTR': '⭐'}
            symbol = symbols.get(currency, currency)
            
            bot.send_message(
                chat_id,
                f"✅ <b>Оплата получена!</b>\n\n"
                f"💰 Сумма: {display_amount} {symbol}\n"
                f"🧾 ID: <code>{charge_id[:16]}...</code>\n\n"
                f"Спасибо за покупку! 🎉"
            )
            
        except Exception as e:
            logger.error(f"Ошибка обработки платежа: {e}")


# Глобальный экземпляр менеджера
polling_manager = BotPollingManager()
