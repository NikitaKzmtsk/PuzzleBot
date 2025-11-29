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
        buttons = post.buttons.all().order_by('order').annotate(reactions_count=Count('reactions'))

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
            # Платежные кнопки требуют специальной настройки

        return {'inline_keyboard': keyboard} if keyboard else None
    
    def send_post(self, chat_id, post):
        """Отправляет пост в Telegram"""
        reply_markup = self.build_inline_keyboard(post)
        
        try:
            if post.post_type == 'text':
                return self.send_message(
                    chat_id=chat_id,
                    text=post.content,
                    reply_markup=reply_markup,
                    protect_content=post.prevent_forwarding
                )
            
            elif post.post_type == 'image' and post.image:
                return self.send_photo(
                    chat_id=chat_id,
                    photo=post.image.path,
                    caption=post.content,
                    reply_markup=reply_markup,
                    protect_content=post.prevent_forwarding
                )
            
            elif post.post_type == 'video' and post.video:
                return self.send_video(
                    chat_id=chat_id,
                    video=post.video.path,
                    caption=post.content,
                    reply_markup=reply_markup,
                    protect_content=post.prevent_forwarding
                )

            elif post.post_type == 'document' and post.document:
                return self.send_document(
                    chat_id=chat_id,
                    document=post.document.path,
                    caption=post.content,
                    reply_markup=reply_markup,
                    protect_content=post.prevent_forwarding
                )
            
            else:
                return self.send_message(
                    chat_id=chat_id,
                    text=post.content or "Сообщение",
                    reply_markup=reply_markup,
                    protect_content=post.prevent_forwarding
                )
                
        except Exception as e:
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
            return response.json()
        except Exception as e:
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
    
    def send_document(self, chat_id, document, caption=None, reply_markup=None, protect_content=False):
        """Отправляет документ"""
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