import logging
from typing import Optional, Dict, Any, Tuple

import requests
from django.utils import timezone
from django.conf import settings

from .models import CRMIntegration, BotUser

logger = logging.getLogger(__name__)


class CRMError(Exception):
    """Исключение для ошибок CRM интеграции"""
    pass


def get_active_integration(owner) -> Optional[CRMIntegration]:
    """Получает активную CRM интеграцию для владельца"""
    return CRMIntegration.objects.filter(
        owner=owner, 
        is_active=True
    ).order_by('-updated_at').first()


def validate_webhook_url(webhook_url: str) -> Tuple[bool, str]:
    """
    Проверяет корректность webhook URL Bitrix24.
    
    Возвращает: (is_valid, message)
    """
    if not webhook_url:
        return False, "Webhook URL не указан"
    
    if not webhook_url.startswith('https://'):
        return False, "Webhook URL должен начинаться с https://"
    
    # Проверяем формат URL Bitrix24
    if '.bitrix24.' not in webhook_url and 'b24.io' not in webhook_url and 'bitrix24.ru' not in webhook_url:
        return False, "URL не похож на Bitrix24 webhook (ожидается домен .bitrix24.* или b24.io)"
    
    if '/rest/' not in webhook_url:
        return False, "URL должен содержать /rest/ (формат: https://ваш-домен.bitrix24.ru/rest/ID/TOKEN/)"
    
    # Проверяем, что URL содержит ID и TOKEN
    parts = webhook_url.split('/rest/')
    if len(parts) < 2:
        return False, "Некорректный формат URL после /rest/"
    
    rest_part = parts[1].strip('/')
    rest_parts = rest_part.split('/')
    
    # Должно быть минимум 2 части: ID и TOKEN
    if len(rest_parts) < 2:
        return False, "URL должен содержать ID и TOKEN (формат: https://домен/rest/ID/TOKEN/)"
    
    return True, "URL корректен"


def test_crm_connection(integration: CRMIntegration) -> Tuple[bool, str]:
    """
    Тестирует подключение к Bitrix24.
    
    Возвращает: (success, message)
    """
    # Используем метод profile для проверки подключения
    base_url = integration.webhook_url.rstrip('/')
    test_url = base_url + '/profile'
    
    try:
        response = requests.get(test_url, timeout=10)
        data = response.json()
        
        if 'result' in data:
            user_info = data['result']
            return True, f"Подключено! Пользователь: {user_info.get('NAME', '')} {user_info.get('LAST_NAME', '')}"
        elif 'error' in data:
            return False, f"Ошибка Bitrix24: {data.get('error_description', data['error'])}"
        else:
            return False, "Неизвестный ответ от Bitrix24"
            
    except requests.exceptions.Timeout:
        return False, "Таймаут подключения к Bitrix24"
    except requests.exceptions.ConnectionError:
        return False, "Не удалось подключиться к Bitrix24"
    except Exception as exc:
        return False, f"Ошибка: {str(exc)}"


def build_lead_payload(bot_user: BotUser, source: str = "TELEGRAM") -> Dict[str, Any]:
    """
    Формирует payload для создания лида в Bitrix24.
    """
    # Формируем имя лида
    user_name = bot_user.first_name or "Пользователь"
    if bot_user.last_name:
        user_name += f" {bot_user.last_name}"
    
    # Формируем комментарий с информацией
    comments = f"""
<b>Источник:</b> Telegram бот "{bot_user.bot.name}"
<b>Telegram ID:</b> {bot_user.telegram_id}
<b>Username:</b> @{bot_user.username or 'не указан'}
<b>Дата регистрации:</b> {bot_user.created_at.strftime('%d.%m.%Y %H:%M')}
    """.strip()
    
    payload = {
        'fields': {
            'TITLE': f"Telegram: {user_name} ({bot_user.bot.name})",
            'NAME': bot_user.first_name or '',
            'LAST_NAME': bot_user.last_name or '',
            'SOURCE_ID': source,
            'SOURCE_DESCRIPTION': f"Telegram бот: {bot_user.bot.name}",
            'COMMENTS': comments,
            'UF_CRM_TELEGRAM_ID': str(bot_user.telegram_id),  # Пользовательское поле
            'UF_CRM_TELEGRAM_USERNAME': bot_user.username or '',  # Пользовательское поле
        },
        'params': {
            'REGISTER_SONET_EVENT': 'Y',  # Создать событие в ленте
        },
    }
    
    # Добавляем IM (мессенджер) если есть username
    if bot_user.username:
        payload['fields']['IM'] = [{
            'VALUE': f"https://t.me/{bot_user.username}",
            'VALUE_TYPE': 'TELEGRAM'
        }]
    
    return payload


def send_lead_to_bitrix(bot_user: BotUser) -> Tuple[bool, Optional[int], str]:
    """
    Отправляет нового пользователя как лид в Bitrix24.
    
    Возвращает: (success, lead_id, message)
    """
    logger.info(f"=== НАЧАЛО ОТПРАВКИ ЛИДА В BITRIX24 ===")
    logger.info(f"Пользователь: {bot_user.telegram_id} ({bot_user.first_name})")
    logger.info(f"Бот: {bot_user.bot.name}")
    logger.info(f"Владелец бота: {bot_user.bot.owner.username}")
    
    integration = get_active_integration(bot_user.bot.owner)
    
    if not integration:
        logger.debug("CRM интеграция не настроена для %s", bot_user.bot.owner)
        return False, None, "CRM интеграция не настроена"
    
    logger.info(f"Найдена интеграция: {integration.name}")
    logger.info(f"Webhook URL: {integration.webhook_url}")
    
    # Проверяем URL
    is_valid, validation_msg = validate_webhook_url(integration.webhook_url)
    if not is_valid:
        logger.warning("Некорректный webhook URL: %s", validation_msg)
        return False, None, validation_msg
    
    # Формируем правильный URL для создания лида
    webhook_url = integration.webhook_url.rstrip('/')
    if not webhook_url.endswith('crm.lead.add'):
        webhook_url = webhook_url + '/crm.lead.add'
    
    logger.info(f"Итоговый URL для запроса: {webhook_url}")
    
    # Формируем payload
    payload = build_lead_payload(bot_user)
    
    try:
        response = requests.post(
            webhook_url, 
            json=payload, 
            timeout=15
        )
        response.raise_for_status()
        data = response.json()
        
        if 'result' in data:
            lead_id = data['result']
            integration.mark_synced()
            logger.info(
                "CRM лид создан: ID=%s для пользователя %s (бот: %s)", 
                lead_id, 
                bot_user.telegram_id,
                bot_user.bot.name
            )
            return True, lead_id, f"Лид #{lead_id} успешно создан"
        
        elif 'error' in data:
            error_msg = data.get('error_description', data['error'])
            logger.warning("Ошибка создания лида: %s", error_msg)
            return False, None, f"Ошибка Bitrix24: {error_msg}"
        
        else:
            logger.warning("Неизвестный ответ от Bitrix24: %s", data)
            return False, None, "Неизвестный ответ от Bitrix24"
            
    except requests.exceptions.Timeout:
        logger.error("Таймаут при отправке лида в Bitrix24")
        return False, None, "Таймаут подключения"
    
    except requests.exceptions.HTTPError as exc:
        logger.error("HTTP ошибка при отправке лида: %s", exc)
        return False, None, f"HTTP ошибка: {exc.response.status_code}"
    
    except requests.exceptions.ConnectionError:
        logger.error("Ошибка подключения к Bitrix24")
        return False, None, "Не удалось подключиться к Bitrix24"
    
    except Exception as exc:
        logger.exception("Неожиданная ошибка при отправке лида")
        return False, None, f"Ошибка: {str(exc)}"


def get_lead_sources(integration: CRMIntegration) -> Dict[str, str]:
    """
    Получает список источников лидов из Bitrix24.
    Полезно для настройки SOURCE_ID.
    """
    # Формируем URL для получения источников
    base_url = integration.webhook_url.rstrip('/')
    sources_url = f"{base_url}/crm.status.list"
    
    try:
        response = requests.get(
            sources_url,
            params={'filter': {'ENTITY_ID': 'SOURCE'}},
            timeout=10
        )
        data = response.json()
        
        if 'result' in data:
            return {
                item['STATUS_ID']: item['NAME'] 
                for item in data['result']
            }
        return {}
        
    except Exception as exc:
        logger.error("Ошибка получения источников: %s", exc)
        return {}

