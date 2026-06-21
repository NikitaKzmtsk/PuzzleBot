from django.db import models
from django.db.models import Count
from django.contrib.auth.models import User
import requests
import json
import os
from django.conf import settings
from django.utils import timezone

class CRMIntegration(models.Model):
    CRM_TYPES = [
        ('bitrix24', 'Bitrix24'),
    ]

    owner = models.ForeignKey(User, on_delete=models.CASCADE, related_name='crm_integrations', verbose_name="Владелец")
    crm_type = models.CharField(max_length=50, choices=CRM_TYPES, default='bitrix24', verbose_name="Тип CRM")
    name = models.CharField(max_length=100, default='Bitrix24', verbose_name="Название интеграции")
    webhook_url = models.URLField(verbose_name="Webhook URL Bitrix24 (crm.lead.add)")
    is_active = models.BooleanField(default=True, verbose_name="Активна")
    last_synced_at = models.DateTimeField(blank=True, null=True, verbose_name="Последняя синхронизация")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Создано")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Обновлено")

    class Meta:
        verbose_name = "CRM интеграция"
        verbose_name_plural = "CRM интеграции"

    def __str__(self):
        return f"{self.owner.username} → {self.name}"

    def mark_synced(self):
        self.last_synced_at = timezone.now()
        self.save(update_fields=['last_synced_at', 'updated_at'])

class TelegramBot(models.Model):
    name = models.CharField(max_length=100, verbose_name="Название бота")
    token = models.CharField(max_length=100, unique=True, verbose_name="Токен бота")
    owner = models.ForeignKey(User, on_delete=models.CASCADE, verbose_name="Владелец")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата создания")
    is_active = models.BooleanField(default=True, verbose_name="Активен")
    webhook_url = models.URLField(blank=True, null=True, verbose_name="Webhook URL")
    payment_provider_token = models.CharField(
        max_length=255, 
        blank=True, 
        null=True, 
        verbose_name="Платёжный токен",
        help_text="Токен платёжного провайдера от @BotFather (или пустой для Telegram Stars)"
    )
    
    def __str__(self):
        return self.name
    
    def get_bot_info(self):
        """Получает информацию о боте из Telegram API"""
        try:
            url = f"https://api.telegram.org/bot{self.token}/getMe"
            response = requests.get(url, timeout=10)
            if response.status_code == 200:
                return response.json()
            return {'ok': False, 'error': f'Status code: {response.status_code}'}
        except Exception as e:
            return {'ok': False, 'error': str(e)}
    
    def get_bot_username(self):
        """Получает username бота"""
        bot_info = self.get_bot_info()
        if bot_info and bot_info.get('ok'):
            return bot_info['result']['username']
        return "Недоступно"
    
    def set_webhook(self):
        """Устанавливает webhook для бота"""
        if not self.webhook_url:
            return {'ok': False, 'error': 'Webhook URL не установлен'}
        
        try:
            url = f"https://api.telegram.org/bot{self.token}/setWebhook"
            payload = {
                'url': self.webhook_url,
                'drop_pending_updates': True
            }
            response = requests.post(url, json=payload, timeout=10)
            return response.json()
        except Exception as e:
            return {'ok': False, 'error': str(e)}
    
    def delete_webhook(self):
        """Удаляет webhook"""
        try:
            url = f"https://api.telegram.org/bot{self.token}/deleteWebhook"
            response = requests.post(url, timeout=10)
            return response.json()
        except Exception as e:
            return {'ok': False, 'error': str(e)}
    
    def build_inline_keyboard(self, post):
        """Формирует inline-клавиатуру с учетом реакций"""
        from posts.models import Button

        keyboard = []
        # Принудительно делаем новый запрос к БД для актуального счётчика
        buttons = Button.objects.filter(post=post).order_by('order').annotate(reactions_count=Count('reactions'))

        for button in buttons:
            if button.button_type == 'url':
                keyboard.append([{
                    'text': button.text,
                    'url': button.url
                }])
            elif button.button_type == 'reaction':
                count = getattr(button, 'reactions_count', 0)
                label = f"{button.text} ({count})" if count else button.text
                keyboard.append([{
                    'text': label,
                    'callback_data': f'reaction_{post.id}_{button.id}'
                }])
            elif button.button_type == 'payment':
                # Платёжные кнопки - показываем сумму
                currency_symbols = {'RUB': '₽', 'USD': '$', 'EUR': '€', 'XTR': '⭐', 'UAH': '₴', 'KZT': '₸', 'BYN': 'Br'}
                symbol = currency_symbols.get(button.payment_currency, button.payment_currency)
                amount = button.payment_amount or 0
                label = f"💳 {button.text} — {amount} {symbol}"
                keyboard.append([{
                    'text': label,
                    'callback_data': f'payment_{post.id}_{button.id}'
                }])

        return {'inline_keyboard': keyboard} if keyboard else None
    
    def send_post(self, chat_id, post):
        """Отправляет пост в Telegram с поддержкой медиа-группы"""
        from posts.models import PostMedia
        
        reply_markup = self.build_inline_keyboard(post)
        media_files = PostMedia.objects.filter(post=post).order_by('order')
        
        try:
            if not media_files.exists():
                # Если нет медиа, отправляем просто текст
                return self.send_message(
                    chat_id=chat_id,
                    text=post.content or "Сообщение",
                    reply_markup=reply_markup,
                    protect_content=post.prevent_forwarding
                )
            
            # Разделяем медиа на группы: фото/видео и документы
            photo_video_files = media_files.filter(media_type__in=['image', 'video'])
            document_files = media_files.filter(media_type='document')
            
            results = []
            
            # Отправляем фото/видео группой
            if photo_video_files.exists():
                result = self.send_media_group(
                    chat_id=chat_id,
                    media_files=photo_video_files,
                    caption=post.content,
                    reply_markup=reply_markup,
                    protect_content=post.prevent_forwarding
                )
                results.append(result)
                
                # Если есть кнопки и отправка успешна, кнопки уже отправлены
                # Для документов кнопки не нужны
                reply_markup = None
            
            # Отправляем документы по одному
            for doc in document_files:
                result = self.send_document_media(
                    chat_id=chat_id,
                    media_obj=doc,
                    caption=post.content if not photo_video_files.exists() else None,
                    reply_markup=reply_markup if not photo_video_files.exists() else None,
                    protect_content=post.prevent_forwarding
                )
                results.append(result)
                reply_markup = None  # Кнопки только к первому сообщению
            
            # Возвращаем результат первой отправки (или последней, если все failed)
            for result in results:
                if result.get('ok'):
                    return result
            
            return results[-1] if results else {'ok': False, 'error': 'No media to send'}
                
        except Exception as e:
            return {'ok': False, 'error': str(e)}
    
    def send_media_group(self, chat_id, media_files, caption=None, reply_markup=None, protect_content=False):
        """Отправляет медиа-группу (до 10 файлов) используя file_id для быстрой отправки"""
        import os
        import logging
        import time
        from requests.exceptions import SSLError, ConnectionError, Timeout
        
        logger = logging.getLogger(__name__)
        logger.info(f"=== SEND MEDIA GROUP ===")
        logger.info(f"Chat ID: {chat_id}")
        logger.info(f"Media files count: {len(list(media_files))}")
        
        url = f"https://api.telegram.org/bot{self.token}/sendMediaGroup"
        
        # Подготавливаем медиа-массив
        media = []
        files_dict = {}
        media_objects_to_update = []  # Для сохранения file_id после загрузки
        
        for idx, media_file in enumerate(media_files[:10]):  # Максимум 10 файлов
            try:
                # Определяем тип медиа
                if media_file.media_type == 'image':
                    media_type = 'photo'
                elif media_file.media_type == 'video':
                    media_type = 'video'
                elif media_file.media_type == 'document':
                    media_type = 'document'
                else:
                    logger.warning(f"Unknown media type: {media_file.media_type}")
                    continue
                
                # Создаем объект медиа
                media_obj = {
                    'type': media_type
                }
                
                # Если есть file_id, используем его (быстрая отправка)
                if media_file.telegram_file_id:
                    logger.info(f"Using cached file_id for file {idx}")
                    media_obj['media'] = media_file.telegram_file_id
                else:
                    # Иначе загружаем файл
                    file_path = media_file.file.path
                    logger.info(f"Uploading new file {idx}: {file_path}")
                    
                    if not os.path.exists(file_path):
                        logger.error(f"File does not exist: {file_path}")
                        continue
                    
                    file_name = os.path.basename(file_path)
                    attach_name = f"file{idx}"
                    
                    media_obj['media'] = f'attach://{attach_name}'
                    files_dict[attach_name] = (file_name, open(file_path, 'rb'))
                    media_objects_to_update.append((idx, media_file))
                    logger.info(f"Added {media_type} to upload queue: {file_name}")
                
                # Добавляем caption только к первому элементу
                if idx == 0 and caption:
                    media_obj['caption'] = caption
                    media_obj['parse_mode'] = 'HTML'
                
                media.append(media_obj)
                
            except Exception as e:
                logger.error(f"Error processing media file {idx}: {e}")
                continue
        
        if not media:
            logger.error("No media files to send")
            return {'ok': False, 'error': 'No media files to send'}
        
        logger.info(f"Sending {len(media)} media files ({len(files_dict)} new uploads)")
        
        # Отправляем медиа-группу с повторными попытками
        payload = {
            'chat_id': chat_id,
            'media': json.dumps(media),
            'protect_content': protect_content
        }
        
        max_retries = 3
        retry_delay = 2  # секунды
        
        for attempt in range(max_retries):
            try:
                logger.info(f"Attempt {attempt + 1}/{max_retries}")
                response = requests.post(url, data=payload, files=files_dict, timeout=60)
                result = response.json()
                
                logger.info(f"Telegram API response: {result}")
                
                # Закрываем все файлы
                for f in files_dict.values():
                    try:
                        f[1].close()
                    except:
                        pass
                
                # Если успешно, сохраняем file_id для будущих отправок
                if result.get('ok'):
                    messages = result.get('result', [])
                    for (idx, media_obj), message in zip(media_objects_to_update, messages):
                        try:
                            # Получаем file_id из ответа
                            if media_obj.media_type == 'image' and 'photo' in message:
                                # Для фото берем самое большое разрешение
                                file_id = message['photo'][-1]['file_id']
                            elif media_obj.media_type == 'video' and 'video' in message:
                                file_id = message['video']['file_id']
                            elif media_obj.media_type == 'document' and 'document' in message:
                                file_id = message['document']['file_id']
                            else:
                                continue
                            
                            # Сохраняем file_id в базу
                            media_obj.telegram_file_id = file_id
                            media_obj.save(update_fields=['telegram_file_id'])
                            logger.info(f"Saved file_id for media {media_obj.id}: {file_id[:20]}...")
                        except Exception as e:
                            logger.error(f"Error saving file_id: {e}")
                    
                    # Отправляем кнопки если нужно
                    if reply_markup:
                        logger.info(f"Sending buttons: {reply_markup}")
                        button_result = self.send_message(
                            chat_id=chat_id,
                            text='.',
                            reply_markup=reply_markup
                        )
                        logger.info(f"Button send result: {button_result}")
                
                return result
                
            except (SSLError, ConnectionError, Timeout) as e:
                logger.warning(f"Network error on attempt {attempt + 1}: {e}")
                
                # Закрываем и переоткрываем файлы для следующей попытки
                for f in files_dict.values():
                    try:
                        f[1].close()
                    except:
                        pass
                
                if attempt < max_retries - 1:
                    logger.info(f"Retrying in {retry_delay} seconds...")
                    time.sleep(retry_delay)
                    
                    # Переоткрываем файлы для следующей попытки
                    for attach_name, (file_name, _) in list(files_dict.items()):
                        try:
                            # Находим соответствующий media_file
                            idx = int(attach_name.replace('file', ''))
                            media_file = list(media_files)[idx]
                            file_path = media_file.file.path
                            files_dict[attach_name] = (file_name, open(file_path, 'rb'))
                        except Exception as reopen_error:
                            logger.error(f"Error reopening file {attach_name}: {reopen_error}")
                    
                    retry_delay *= 2  # Увеличиваем задержку
                else:
                    # Последняя попытка не удалась
                    return {'ok': False, 'error': f'Max retries exceeded: {str(e)}'}
                    
            except Exception as e:
                logger.error(f"Unexpected error: {e}")
                # Закрываем файлы в случае ошибки
                for f in files_dict.values():
                    try:
                        f[1].close()
                    except:
                        pass
                return {'ok': False, 'error': str(e)}

    def edit_message_reply_markup(self, chat_id, message_id, reply_markup):
        """Обновляет inline-клавиатуру сообщения"""
        url = f"https://api.telegram.org/bot{self.token}/editMessageReplyMarkup"
        payload = {
            'chat_id': chat_id,
            'message_id': message_id,
            'reply_markup': json.dumps(reply_markup) if reply_markup else None,
        }
        try:
            response = requests.post(url, json=payload, timeout=10)
            return response.json()
        except Exception as e:
            return {'ok': False, 'error': str(e)}

    def answer_callback_query(self, callback_query_id, text=None, show_alert=False):
        """Отвечает на callback query, чтобы убрать индикатор ожидания"""
        url = f"https://api.telegram.org/bot{self.token}/answerCallbackQuery"
        payload = {
            'callback_query_id': callback_query_id,
            'show_alert': show_alert,
        }
        if text:
            payload['text'] = text
        try:
            response = requests.post(url, json=payload, timeout=10)
            return response.json()
        except Exception as e:
            return {'ok': False, 'error': str(e)}
    
    def send_message(self, chat_id, text, reply_markup=None, protect_content=False):
        """Отправляет текстовое сообщение"""
        import logging
        logger = logging.getLogger(__name__)
        
        url = f"https://api.telegram.org/bot{self.token}/sendMessage"
        payload = {
            'chat_id': chat_id,
            'text': text,
            'parse_mode': 'HTML',
            'protect_content': protect_content
        }
        
        if reply_markup:
            payload['reply_markup'] = json.dumps(reply_markup)
        
        try:
            response = requests.post(url, json=payload, timeout=10)
            result = response.json()
            
            # Логируем ошибки для отладки
            if not result.get('ok'):
                logger.error(f"Telegram API error: {result.get('description', 'Unknown')}")
                logger.error(f"Message text (first 200 chars): {text[:200]}")
            
            return result
        except Exception as e:
            logger.error(f"Exception in send_message: {e}")
            return {'ok': False, 'error': str(e)}
    
    def send_photo(self, chat_id, photo, caption=None, reply_markup=None, protect_content=False):
        """Отправляет фото"""
        url = f"https://api.telegram.org/bot{self.token}/sendPhoto"
        
        try:
            with open(photo, 'rb') as photo_file:
                files = {'photo': photo_file}
                payload = {
                    'chat_id': chat_id,
                    'protect_content': protect_content
                }
                
                if caption:
                    payload['caption'] = caption
                    payload['parse_mode'] = 'HTML'
                
                if reply_markup:
                    payload['reply_markup'] = json.dumps(reply_markup)
                
                response = requests.post(url, data=payload, files=files, timeout=30)
                return response.json()
        except Exception as e:
            return {'ok': False, 'error': str(e)}
    
    def send_document_media(self, chat_id, media_obj, caption=None, reply_markup=None, protect_content=False):
        """Отправляет документ используя file_id если доступен"""
        import logging
        logger = logging.getLogger(__name__)
        
        url = f"https://api.telegram.org/bot{self.token}/sendDocument"
        
        try:
            payload = {
                'chat_id': chat_id,
                'protect_content': protect_content
            }
            
            if caption:
                payload['caption'] = caption
                payload['parse_mode'] = 'HTML'
            
            if reply_markup:
                payload['reply_markup'] = json.dumps(reply_markup)
            
            # Если есть file_id, используем его
            if media_obj.telegram_file_id:
                logger.info(f"Using cached file_id for document")
                payload['document'] = media_obj.telegram_file_id
                response = requests.post(url, data=payload, timeout=30)
                return response.json()
            else:
                # Иначе загружаем файл
                logger.info(f"Uploading new document: {media_obj.file.path}")
                with open(media_obj.file.path, 'rb') as doc_file:
                    files = {'document': doc_file}
                    response = requests.post(url, data=payload, files=files, timeout=60)
                    result = response.json()
                    
                    # Сохраняем file_id
                    if result.get('ok') and 'document' in result.get('result', {}):
                        file_id = result['result']['document']['file_id']
                        media_obj.telegram_file_id = file_id
                        media_obj.save(update_fields=['telegram_file_id'])
                        logger.info(f"Saved file_id for document {media_obj.id}")
                    
                    return result
        except Exception as e:
            logger.error(f"Error sending document: {e}")
            return {'ok': False, 'error': str(e)}
    
    def send_document(self, chat_id, document, caption=None, reply_markup=None, protect_content=False):
        """Отправляет документ (legacy метод для обратной совместимости)"""
        url = f"https://api.telegram.org/bot{self.token}/sendDocument"
        
        try:
            with open(document, 'rb') as doc_file:
                files = {'document': doc_file}
                payload = {
                    'chat_id': chat_id,
                    'protect_content': protect_content
                }
                
                if caption:
                    payload['caption'] = caption
                    payload['parse_mode'] = 'HTML'
                
                if reply_markup:
                    payload['reply_markup'] = json.dumps(reply_markup)
                
                response = requests.post(url, data=payload, files=files, timeout=30)
                return response.json()
        except Exception as e:
            return {'ok': False, 'error': str(e)}

    def send_video(self, chat_id, video, caption=None, reply_markup=None, protect_content=False):
        """Отправляет видео"""
        url = f"https://api.telegram.org/bot{self.token}/sendVideo"

        try:
            with open(video, 'rb') as video_file:
                files = {'video': video_file}
                payload = {
                    'chat_id': chat_id,
                    'protect_content': protect_content
                }

                if caption:
                    payload['caption'] = caption
                    payload['parse_mode'] = 'HTML'

                if reply_markup:
                    payload['reply_markup'] = json.dumps(reply_markup)

                response = requests.post(url, data=payload, files=files, timeout=30)
                return response.json()
        except Exception as e:
            return {'ok': False, 'error': str(e)}
    
    def get_updates(self):
        """Получает обновления бота"""
        try:
            url = f"https://api.telegram.org/bot{self.token}/getUpdates"
            response = requests.get(url, timeout=10)
            if response.status_code == 200:
                return response.json()
            return None
        except Exception as e:
            return None
    
    def get_chat_members_count(self, chat_id):
        """Получает количество участников чата"""
        try:
            url = f"https://api.telegram.org/bot{self.token}/getChatMembersCount"
            payload = {'chat_id': chat_id}
            response = requests.post(url, json=payload, timeout=10)
            if response.status_code == 200:
                return response.json()
            return None
        except Exception as e:
            return None

    def send_invoice(self, chat_id, title, description, payload, currency, amount, button_text="Оплатить"):
        """
        Отправляет счёт на оплату.
        
        Args:
            chat_id: ID чата
            title: Название товара/услуги
            description: Описание
            payload: Уникальный идентификатор платежа
            currency: Валюта (RUB, USD, EUR, XTR для Stars)
            amount: Сумма в минимальных единицах (копейки/центы) или Stars
            button_text: Текст кнопки оплаты
        """
        url = f"https://api.telegram.org/bot{self.token}/sendInvoice"
        
        # Для Telegram Stars не нужен provider_token
        is_stars = currency == 'XTR'
        
        payload_data = {
            'chat_id': chat_id,
            'title': title,
            'description': description,
            'payload': payload,
            'currency': currency,
            'prices': [{'label': title, 'amount': amount}],
        }
        
        # Добавляем provider_token только для обычных валют
        if not is_stars:
            if not self.payment_provider_token:
                return {'ok': False, 'error': 'Платёжный токен не настроен'}
            payload_data['provider_token'] = self.payment_provider_token
        else:
            # Для Stars provider_token должен быть пустой строкой
            payload_data['provider_token'] = ''
        
        # Кастомная кнопка оплаты
        if button_text != "Оплатить":
            payload_data['start_parameter'] = 'pay'
        
        try:
            response = requests.post(url, json=payload_data, timeout=15)
            return response.json()
        except Exception as e:
            return {'ok': False, 'error': str(e)}

    def answer_pre_checkout_query(self, pre_checkout_query_id, ok=True, error_message=None):
        """Отвечает на pre_checkout_query (подтверждение платежа)"""
        url = f"https://api.telegram.org/bot{self.token}/answerPreCheckoutQuery"
        
        payload = {
            'pre_checkout_query_id': pre_checkout_query_id,
            'ok': ok,
        }
        
        if not ok and error_message:
            payload['error_message'] = error_message
        
        try:
            response = requests.post(url, json=payload, timeout=10)
            return response.json()
        except Exception as e:
            return {'ok': False, 'error': str(e)}

    class Meta:
        verbose_name = "Телеграм бот"
        verbose_name_plural = "Телеграм боты"


class BotUser(models.Model):
    bot = models.ForeignKey(TelegramBot, on_delete=models.CASCADE, verbose_name="Бот")
    telegram_id = models.BigIntegerField(verbose_name="ID в Telegram")
    username = models.CharField(max_length=100, blank=True, null=True, verbose_name="Username")
    first_name = models.CharField(max_length=100, blank=True, null=True, verbose_name="Имя")
    last_name = models.CharField(max_length=100, blank=True, null=True, verbose_name="Фамилия")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата регистрации")
    last_activity = models.DateTimeField(auto_now=True, verbose_name="Последняя активность")
    
    class Meta:
        unique_together = ['bot', 'telegram_id']
        verbose_name = "Пользователь бота"
        verbose_name_plural = "Пользователи ботов"
    
    def __str__(self):
        return f"{self.telegram_id} ({self.bot.name})"


class DailyStatistics(models.Model):
    """Ежедневная статистика по боту для аналитики"""
    bot = models.ForeignKey(TelegramBot, on_delete=models.CASCADE, related_name='daily_stats', verbose_name="Бот")
    date = models.DateField(verbose_name="Дата")
    
    # Подписчики
    new_users = models.IntegerField(default=0, verbose_name="Новых подписчиков")
    total_users = models.IntegerField(default=0, verbose_name="Всего подписчиков")
    
    # Реакции
    total_reactions = models.IntegerField(default=0, verbose_name="Всего реакций")
    
    # Платежи
    total_payments = models.IntegerField(default=0, verbose_name="Количество платежей")
    total_revenue = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name="Доход")
    
    # Сообщения
    messages_sent = models.IntegerField(default=0, verbose_name="Отправлено сообщений")
    
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Создано")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Обновлено")
    
    class Meta:
        unique_together = ['bot', 'date']
        verbose_name = "Ежедневная статистика"
        verbose_name_plural = "Ежедневная статистика"
        ordering = ['-date']
    
    def __str__(self):
        return f"{self.bot.name} - {self.date}"


class UserActivity(models.Model):
    """Детальная активность пользователя для аналитики"""
    ACTIVITY_TYPES = [
        ('subscription', 'Подписка'),
        ('unsubscription', 'Отписка'),
        ('reaction', 'Реакция'),
        ('payment', 'Платёж'),
        ('message_sent', 'Сообщение отправлено'),
        ('message_received', 'Сообщение получено'),
        ('button_click', 'Клик по кнопке'),
    ]
    
    bot = models.ForeignKey(TelegramBot, on_delete=models.CASCADE, related_name='activities', verbose_name="Бот")
    bot_user = models.ForeignKey(BotUser, on_delete=models.CASCADE, related_name='activities', verbose_name="Пользователь")
    activity_type = models.CharField(max_length=20, choices=ACTIVITY_TYPES, verbose_name="Тип активности")
    
    # Дополнительные данные (JSON для гибкости)
    metadata = models.JSONField(default=dict, blank=True, verbose_name="Метаданные")
    
    # Связь с постом (если применимо)
    post_id = models.IntegerField(null=True, blank=True, verbose_name="ID поста")
    
    # Денежные данные (для платежей)
    amount = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True, verbose_name="Сумма")
    currency = models.CharField(max_length=3, null=True, blank=True, verbose_name="Валюта")
    
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата")
    
    class Meta:
        verbose_name = "Активность пользователя"
        verbose_name_plural = "Активности пользователей"
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['bot', 'created_at']),
            models.Index(fields=['bot_user', 'created_at']),
            models.Index(fields=['activity_type', 'created_at']),
        ]
    
    def __str__(self):
        return f"{self.bot_user.telegram_id} - {self.get_activity_type_display()} - {self.created_at:%d.%m.%Y %H:%M}"


class KnowledgeBaseCategory(models.Model):
    """Категория для базы знаний"""
    bot = models.ForeignKey(
        TelegramBot, 
        on_delete=models.CASCADE, 
        related_name='knowledge_categories',
        verbose_name="Бот"
    )
    name = models.CharField(max_length=100, verbose_name="Название категории")
    description = models.TextField(blank=True, verbose_name="Описание")
    order = models.IntegerField(default=0, verbose_name="Порядок")
    
    class Meta:
        verbose_name = "Категория базы знаний"
        verbose_name_plural = "Категории базы знаний"
        ordering = ['order', 'name']
    
    def __str__(self):
        return f"{self.bot.name}: {self.name}"


class KnowledgeBase(models.Model):
    """База знаний для умного автоответчика"""
    bot = models.ForeignKey(TelegramBot, on_delete=models.CASCADE, related_name='knowledge_items', verbose_name="Бот")
    
    # Категория
    category = models.ForeignKey(
        KnowledgeBaseCategory,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='items',
        verbose_name="Категория"
    )
    
    # Вопрос/тема
    question = models.CharField(max_length=255, verbose_name="Вопрос/тема")
    
    # Ключевые слова для поиска (через запятую)
    keywords = models.TextField(
        verbose_name="Ключевые слова",
        help_text="Ключевые слова через запятую (например: цена, стоимость, сколько стоит)"
    )
    
    # Основной ответ
    answer = models.TextField(verbose_name="Ответ")
    
    # Альтернативные ответы для A/B тестирования
    answer_variant_b = models.TextField(
        blank=True,
        verbose_name="Вариант ответа B",
        help_text="Альтернативный ответ для A/B тестирования"
    )
    
    # Приоритет (выше число = выше приоритет)
    priority = models.IntegerField(default=0, verbose_name="Приоритет")
    
    # Активность
    is_active = models.BooleanField(default=True, verbose_name="Активно")
    
    # Для точного совпадения команды
    exact_match = models.BooleanField(
        default=False, 
        verbose_name="Точное совпадение",
        help_text="Если включено, ответ сработает только при полном совпадении текста"
    )
    
    # Теги для быстрой фильтрации
    tags = models.CharField(
        max_length=255,
        blank=True,
        verbose_name="Теги",
        help_text="Теги через запятую (например: faq, pricing, support)"
    )
    
    # Статистика использования
    use_count = models.IntegerField(default=0, verbose_name="Количество использований")
    
    # A/B тестирование
    ab_test_enabled = models.BooleanField(
        default=False,
        verbose_name="A/B тестирование",
        help_text="Случайно показывать вариант A или B"
    )
    variant_a_count = models.IntegerField(default=0, verbose_name="Показов варианта A")
    variant_b_count = models.IntegerField(default=0, verbose_name="Показов варианта B")
    
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Создано")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Обновлено")
    
    class Meta:
        verbose_name = "Запись базы знаний"
        verbose_name_plural = "База знаний"
        ordering = ['-priority', 'question']
    
    def __str__(self):
        return f"{self.bot.name}: {self.question[:50]}"
    
    def get_keywords_list(self):
        """Возвращает список ключевых слов"""
        return [kw.strip().lower() for kw in self.keywords.split(',') if kw.strip()]
    
    def get_tags_list(self):
        """Возвращает список тегов"""
        return [tag.strip().lower() for tag in self.tags.split(',') if tag.strip()]
    
    def get_random_answer(self):
        """
        Возвращает ответ с учётом A/B тестирования
        
        Если включено A/B тестирование - случайно выбирает вариант A или B
        """
        import random
        
        if self.ab_test_enabled and self.answer_variant_b:
            # Случайный выбор варианта
            if random.random() < 0.5:
                self.variant_a_count += 1
                self.save(update_fields=['variant_a_count'])
                return self.answer
            else:
                self.variant_b_count += 1
                self.save(update_fields=['variant_b_count'])
                return self.answer_variant_b
        
        return self.answer
    
    def increment_use_count(self):
        """Увеличивает счётчик использований"""
        self.use_count += 1
        self.save(update_fields=['use_count'])


class AIDialogSession(models.Model):
    """Сессия диалога с пользователем для контекста"""
    bot_user = models.OneToOneField(
        BotUser, 
        on_delete=models.CASCADE, 
        related_name='dialog_session',
        verbose_name="Пользователь"
    )
    
    # История диалога (последние N сообщений)
    history = models.JSONField(default=list, verbose_name="История диалога")
    
    # Последний найденный ответ
    last_matched_knowledge = models.ForeignKey(
        KnowledgeBase, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True,
        verbose_name="Последний совпавший ответ"
    )
    
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Создано")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Обновлено")
    
    class Meta:
        verbose_name = "Сессия диалога"
        verbose_name_plural = "Сессии диалогов"
    
    def __str__(self):
        return f"Диалог: {self.bot_user.telegram_id}"
    
    def add_message(self, role, text, max_history=10):
        """Добавляет сообщение в историю"""
        self.history.append({
            'role': role,
            'text': text,
            'timestamp': timezone.now().isoformat()
        })
        # Оставляем только последние N сообщений
        if len(self.history) > max_history:
            self.history = self.history[-max_history:]
        self.save(update_fields=['history', 'updated_at'])
    
    def get_context(self, max_messages=5):
        """Возвращает контекст последних сообщений"""
        return self.history[-max_messages:] if self.history else []


class BotSettings(models.Model):
    """Настройки бота для автоответчика"""
    bot = models.OneToOneField(
        TelegramBot, 
        on_delete=models.CASCADE, 
        related_name='bot_settings',
        verbose_name="Бот"
    )
    
    # Включение/выключение автоответчика
    auto_reply_enabled = models.BooleanField(
        default=True, 
        verbose_name="Автоответчик включен"
    )
    
    # Сообщение по умолчанию (если нет подходящего ответа в базе знаний)
    default_reply = models.TextField(
        default="Спасибо за сообщение! Я передам ваш вопрос администратору.",
        verbose_name="Ответ по умолчанию"
    )
    
    # Сообщение приветствия
    welcome_message = models.TextField(
        default="Привет! Я умный бот. Задайте мне вопрос, и я постараюсь помочь!",
        verbose_name="Приветственное сообщение"
    )
    
    # Максимальное количество сообщений в истории
    max_history_messages = models.IntegerField(
        default=10, 
        verbose_name="Макс. сообщений в истории"
    )
    
    # Включить контекстные ответы (учитывать историю диалога)
    context_enabled = models.BooleanField(
        default=True, 
        verbose_name="Контекстные ответы"
    )
    
    # ============ LLM НАСТРОЙКИ ============
    llm_enabled = models.BooleanField(
        default=False,
        verbose_name="Включить LLM",
        help_text="Использовать языковую модель для генерации ответов"
    )
    
    LLM_PROVIDER_CHOICES = [
        ('groq', 'Groq'),
    ]
    
    llm_provider = models.CharField(
        max_length=20,
        choices=LLM_PROVIDER_CHOICES,
        default='groq',
        verbose_name="LLM провайдер"
    )
    
    # API ключ теперь хранится в settings.py (GROQ_API_KEY)
    # llm_api_key удалено - используйте settings.GROQ_API_KEY
    
    llm_model = models.CharField(
        max_length=100,
        blank=True,
        default='llama-3.3-70b-versatile',
        verbose_name="Модель",
        help_text="Groq: llama-3.3-70b-versatile, llama-3.1-70b-versatile, mixtral-8x7b-32768, gemma2-9b-it"
    )
    
    llm_base_url = models.URLField(
        max_length=255,
        blank=True,
        null=True,
        verbose_name="Base URL (для custom провайдера)",
        help_text="Например: http://localhost:11434/v1 для Ollama"
    )
    
    llm_folder_id = models.CharField(
        max_length=100,
        blank=True,
        verbose_name="Folder ID (для YandexGPT)"
    )
    
    llm_system_prompt = models.TextField(
        blank=True,
        default="Ты - полезный ассистент для Telegram бота. Отвечай кратко и по делу на русском языке. Используй HTML-форматирование для ответов: <b>жирный</b>, <i>курсив</i>.",
        verbose_name="Системный промпт",
        help_text="Инструкция для LLM о том, как отвечать"
    )
    
    llm_max_tokens = models.IntegerField(
        default=500,
        verbose_name="Макс. токенов в ответе"
    )
    
    llm_temperature = models.FloatField(
        default=0.7,
        verbose_name="Temperature",
        help_text="От 0 (точность) до 1 (креативность)"
    )
    
    # ============ РЕЖИМЫ РАБОТЫ ============
    MODE_CHOICES = [
        ('knowledge_base', 'База знаний'),
        ('llm', 'Только LLM'),
        ('hybrid', 'Гибридный (база знаний + LLM)'),
    ]
    
    response_mode = models.CharField(
        max_length=20,
        choices=MODE_CHOICES,
        default='hybrid',
        verbose_name="Режим ответов",
        help_text="Как генерировать ответы пользователям"
    )
    
    # Порог уверенности для базы знаний (0.0 - 1.0)
    knowledge_confidence_threshold = models.FloatField(
        default=0.3,
        verbose_name="Порог уверенности",
        help_text="Минимальный уровень совпадения для использования ответа из базы знаний"
    )
    
    # Если нет ответа в базе знаний - использовать LLM
    fallback_to_llm = models.BooleanField(
        default=True,
        verbose_name="Fallback на LLM",
        help_text="Использовать LLM если в базе знаний нет подходящего ответа"
    )
    
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Создано")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Обновлено")
    
    class Meta:
        verbose_name = "Настройки бота"
        verbose_name_plural = "Настройки ботов"
    
    def __str__(self):
        return f"Настройки: {self.bot.name}"
    
    def get_effective_system_prompt(self):
        """Возвращает эффективный системный промпт"""
        if self.llm_system_prompt:
            return self.llm_system_prompt
        
        # Дефолтный промпт с информацией о боте
        return f"""Ты - ассистент Telegram бота "{self.bot.name}".
Отвечай на русском языке, кратко и по делу.
Используй HTML-форматирование: <b>жирный</b>, <i>курсив</i>, <a href="url">ссылка</a>.
Если не знаешь ответа - честно признай это."""


class AIResponseLog(models.Model):
    """Лог ответов автоответчика для аналитики"""
    
    RESPONSE_SOURCE_CHOICES = [
        ('knowledge_base', 'База знаний'),
        ('llm', 'LLM'),
        ('default', 'По умолчанию'),
        ('command', 'Команда'),
    ]
    
    bot = models.ForeignKey(
        TelegramBot,
        on_delete=models.CASCADE,
        related_name='ai_response_logs',
        verbose_name="Бот"
    )
    bot_user = models.ForeignKey(
        BotUser,
        on_delete=models.CASCADE,
        related_name='ai_response_logs',
        verbose_name="Пользователь"
    )
    
    # Входящее сообщение
    user_message = models.TextField(verbose_name="Сообщение пользователя")
    
    # Ответ
    bot_response = models.TextField(verbose_name="Ответ бота")
    
    # Источник ответа
    response_source = models.CharField(
        max_length=20,
        choices=RESPONSE_SOURCE_CHOICES,
        verbose_name="Источник ответа"
    )
    
    # Метаданные
    matched_knowledge = models.ForeignKey(
        KnowledgeBase,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name="Совпавшая запись базы знаний"
    )
    confidence_score = models.FloatField(
        null=True,
        blank=True,
        verbose_name="Уверенность"
    )
    llm_model_used = models.CharField(
        max_length=100,
        blank=True,
        verbose_name="Использованная модель LLM"
    )
    tokens_used = models.IntegerField(
        null=True,
        blank=True,
        verbose_name="Использовано токенов"
    )
    
    # Оценка пользователя (если применимо)
    user_rating = models.IntegerField(
        null=True,
        blank=True,
        verbose_name="Оценка пользователя",
        help_text="От 1 до 5"
    )
    
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Создано")
    
    class Meta:
        verbose_name = "Лог ответа"
        verbose_name_plural = "Логи ответов"
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['bot', 'created_at']),
            models.Index(fields=['response_source', 'created_at']),
        ]
    
    def __str__(self):
        return f"{self.bot.name}: {self.response_source} ({self.created_at:%d.%m %H:%M})"
