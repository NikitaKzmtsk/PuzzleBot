import logging
from typing import Optional

import requests
from django.utils import timezone

from .models import CRMIntegration, BotUser

logger = logging.getLogger(__name__)


def get_active_integration(owner) -> Optional[CRMIntegration]:
    return CRMIntegration.objects.filter(owner=owner, is_active=True).order_by('-updated_at').first()


def send_lead_to_bitrix(bot_user: BotUser):
    integration = get_active_integration(bot_user.bot.owner)
    if not integration:
        return

    payload = {
        'fields': {
            'TITLE': f"Puzzlebot: {bot_user.bot.name}",
            'NAME': bot_user.first_name or '',
            'LAST_NAME': bot_user.last_name or '',
            'PHONE': [{'VALUE': '', 'VALUE_TYPE': 'WORK'}],
            'COMMENTS': f"Telegram ID: {bot_user.telegram_id}",
        },
        'params': {'REGISTER_SONET_EVENT': 'Y'},
    }

    try:
        response = requests.post(integration.webhook_url, json=payload, timeout=10)
        data = response.json()
        if data.get('result'):
            integration.mark_synced()
            logger.info("CRM lead created: %s", data['result'])
        else:
            logger.warning("CRM lead error: %s", data)
    except Exception as exc:
        logger.error("CRM lead exception: %s", exc)

