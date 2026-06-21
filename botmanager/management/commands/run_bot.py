from django.core.management.base import BaseCommand
from django.db.models import Q, Count
from django.utils import timezone
from botmanager.models import TelegramBot, BotUser
from botmanager.crm import send_lead_to_bitrix
from posts.models import Button, Reaction, Payment
import requests
import time


class Command(BaseCommand):
    help = 'Запускает бота в режиме long polling'

    def add_arguments(self, parser):
        parser.add_argument(
            '--bot',
            dest='bot_identifier',
            help='Название, ID или токен бота. По умолчанию берётся первый активный бот.',
        )

    def handle(self, *args, **options):
        bots = TelegramBot.objects.filter(is_active=True)

        identifier = options.get('bot_identifier')
        bot = None

        if identifier:
            bot_filter = Q(name__iexact=identifier) | Q(token=identifier)
            if identifier.isdigit():
                bot_filter |= Q(pk=int(identifier))
            bot = bots.filter(bot_filter).first()
            if not bot:
                self.stdout.write(self.style.ERROR(f"❌ Бот '{identifier}' не найден"))
                return
        else:
            bot = bots.first()

        if not bot:
            self.stdout.write(self.style.ERROR("❌ Активные боты не найдены"))
            return
            
        self.stdout.write(self.style.SUCCESS(f"🚀 Бот запущен: {bot.name}"))
        self.stdout.write("📱 Напишите боту /start в Telegram")
        self.stdout.write("-" * 40)
        
        offset = 0
        while True:
            try:
                url = f"https://api.telegram.org/bot{bot.token}/getUpdates"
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
                        
                        if 'message' in update:
                            msg = update['message']
                            if 'successful_payment' in msg:
                                self.process_successful_payment(bot, msg)
                            else:
                                self.process_message(bot, msg)
                        elif 'callback_query' in update:
                            self.process_callback(bot, update['callback_query'])
                        elif 'pre_checkout_query' in update:
                            self.process_pre_checkout(bot, update['pre_checkout_query'])
                            
            except requests.exceptions.Timeout:
                continue
            except Exception as e:
                self.stdout.write(self.style.ERROR(f"❌ Ошибка: {e}"))
                time.sleep(5)

    def get_or_create_user(self, bot, user_data):
        """Получает или создаёт пользователя"""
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
        else:
            try:
                success, lead_id, msg = send_lead_to_bitrix(user)
                if success:
                    self.stdout.write(self.style.SUCCESS(f"   📤 CRM: Лид #{lead_id}"))
            except Exception:
                pass
        
        return user, created

    def process_message(self, bot, message):
        """Обрабатывает входящие сообщения"""
        try:
            chat_id = message['chat']['id']
            text = message.get('text', '')
            user_data = message['from']
            name = user_data.get('first_name', 'друг')
            
            self.stdout.write(f"💬 {name}: {text[:50]}")
            
            user, created = self.get_or_create_user(bot, user_data)
            
            if text == '/start':
                self.cmd_start(bot, chat_id, name)
            elif text == '/help':
                self.cmd_help(bot, chat_id)
            elif text == '/status':
                self.cmd_status(bot, chat_id)
            elif text.startswith('/'):
                bot.send_message(chat_id, "❓ Неизвестная команда. Напиши /help")
            else:
                bot.send_message(chat_id, f"👋 {name}, используй /help для списка команд")
                
        except Exception as e:
            self.stdout.write(self.style.ERROR(f"   ❌ {e}"))

    def cmd_start(self, bot, chat_id, name):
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
        self.stdout.write(self.style.SUCCESS("   ✅ /start"))

    def cmd_help(self, bot, chat_id):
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
        self.stdout.write(self.style.SUCCESS("   ✅ /help"))

    def cmd_status(self, bot, chat_id):
        """Команда /status"""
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
• Режим: Long Polling"""
        else:
            text = "❌ Ошибка получения статуса"
        
        bot.send_message(chat_id, text)
        self.stdout.write(self.style.SUCCESS("   ✅ /status"))

    def process_callback(self, bot, callback):
        """Обрабатывает нажатия на кнопки"""
        try:
            callback_id = callback['id']
            chat_id = callback['message']['chat']['id']
            message_id = callback['message']['message_id']
            data = callback['data']
            user_data = callback['from']
            
            self.stdout.write(f"🔘 Callback: {data}")
            
            bot_user, _ = self.get_or_create_user(bot, user_data)
            
            # Реакции
            if data.startswith('reaction_'):
                self.handle_reaction(bot, callback_id, chat_id, message_id, data, bot_user)
            
            # Платежи
            elif data.startswith('payment_'):
                self.handle_payment_button(bot, callback_id, chat_id, data, bot_user)
            
            else:
                bot.answer_callback_query(callback_id)
                
        except Exception as e:
            self.stdout.write(self.style.ERROR(f"   ❌ Callback: {e}"))

    def handle_reaction(self, bot, callback_id, chat_id, message_id, data, bot_user):
        """Обрабатывает реакции"""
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
            # Обновляем клавиатуру с новым счётчиком
            reply_markup = bot.build_inline_keyboard(button.post)
            if reply_markup:
                result = bot.edit_message_reply_markup(chat_id, message_id, reply_markup)
                if result.get('ok'):
                    self.stdout.write(self.style.SUCCESS(f"   ✅ Клавиатура обновлена"))
                else:
                    self.stdout.write(self.style.WARNING(f"   ⚠️ Не удалось обновить: {result.get('description', 'unknown')}"))
            bot.answer_callback_query(callback_id, "✅ Голос учтён!")
            self.stdout.write(self.style.SUCCESS(f"   ✅ Реакция на кнопку #{button_id}"))
        else:
            bot.answer_callback_query(callback_id, "Вы уже голосовали", show_alert=True)

    def handle_payment_button(self, bot, callback_id, chat_id, data, bot_user):
        """Обрабатывает нажатие на платёжную кнопку"""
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
        
        # Формируем payload
        payload = f"btn_{button.id}_user_{bot_user.id}"
        description = button.payment_description or f"Оплата: {button.text}"
        
        # Отправляем инвойс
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
            self.stdout.write(self.style.SUCCESS(f"   💳 Инвойс отправлен"))
        else:
            error = result.get('description', 'Ошибка')
            bot.answer_callback_query(callback_id, f"❌ {error}", show_alert=True)
            self.stdout.write(self.style.ERROR(f"   ❌ Инвойс: {error}"))

    def process_pre_checkout(self, bot, query):
        """Подтверждает платёж перед оплатой"""
        try:
            query_id = query['id']
            payload = query['invoice_payload']
            
            self.stdout.write(f"💰 Pre-checkout: {payload}")
            
            # Подтверждаем платёж
            bot.answer_pre_checkout_query(query_id, ok=True)
            self.stdout.write(self.style.SUCCESS("   ✅ Платёж подтверждён"))
            
        except Exception as e:
            self.stdout.write(self.style.ERROR(f"   ❌ Pre-checkout: {e}"))

    def process_successful_payment(self, bot, message):
        """Обрабатывает успешный платёж"""
        try:
            chat_id = message['chat']['id']
            user_data = message['from']
            payment = message['successful_payment']
            
            currency = payment['currency']
            amount = payment['total_amount']
            payload = payment['invoice_payload']
            charge_id = payment.get('telegram_payment_charge_id', '')
            provider_id = payment.get('provider_payment_charge_id', '')
            
            self.stdout.write(f"💵 Платёж: {amount} {currency}")
            
            bot_user, _ = self.get_or_create_user(bot, user_data)
            
            # Находим кнопку
            button = None
            if payload.startswith('btn_'):
                parts = payload.split('_')
                if len(parts) >= 2:
                    try:
                        button = Button.objects.get(pk=parts[1])
                    except Button.DoesNotExist:
                        pass
            
            # Сохраняем платёж
            Payment.objects.create(
                button=button,
                bot_user=bot_user,
                amount=amount / 100 if currency != 'XTR' else amount,
                currency=currency,
                telegram_payment_charge_id=charge_id,
                provider_payment_charge_id=provider_id,
                invoice_payload=payload,
                status=Payment.Status.COMPLETED,
                completed_at=timezone.now()
            )
            
            # Отправляем подтверждение
            symbols = {'RUB': '₽', 'USD': '$', 'EUR': '€', 'XTR': '⭐'}
            symbol = symbols.get(currency, currency)
            display_amount = amount / 100 if currency != 'XTR' else amount
            
            bot.send_message(
                chat_id,
                f"✅ <b>Оплата получена!</b>\n\n"
                f"💰 Сумма: {display_amount} {symbol}\n"
                f"🧾 ID: <code>{charge_id[:16]}...</code>\n\n"
                f"Спасибо за покупку! 🎉"
            )
            
            self.stdout.write(self.style.SUCCESS(f"   ✅ Платёж сохранён"))
            
        except Exception as e:
            self.stdout.write(self.style.ERROR(f"   ❌ Платёж: {e}"))
