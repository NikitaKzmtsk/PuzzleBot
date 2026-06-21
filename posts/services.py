import logging
import os
import sys
import threading
import time
import uuid
from datetime import timedelta
from typing import Callable, Iterable, Optional, Tuple

from django.conf import settings
from django.db import close_old_connections, transaction
from django.utils import timezone

from botmanager.models import BotUser
from .models import Scenario, ScenarioDelivery

logger = logging.getLogger(__name__)
_worker_started = False


def schedule_scenario_for_users(
    scenario: Scenario,
    users: Iterable[BotUser],
    *,
    replace_existing: bool = False,
) -> Tuple[uuid.UUID, int]:
    """
    Создает очередь отправок для сценария по всем пользователям.

    Возвращает tuple (run_id, количество_созданных_отправок).
    """
    steps = list(scenario.steps.order_by('order'))
    user_list = list(users)

    if not steps:
        raise ValueError("У сценария нет шагов")
    if not user_list:
        raise ValueError("Нет пользователей для запуска сценария")

    with transaction.atomic():
        if replace_existing or getattr(settings, 'SCENARIO_WORKER_PURGE_PENDING', True):
            ScenarioDelivery.objects.filter(
                scenario=scenario,
                status=ScenarioDelivery.Status.PENDING,
            ).delete()

        run_id = uuid.uuid4()
        now = timezone.now()
        deliveries = []

        for bot_user in user_list:
            scheduled_time = now
            for step in steps:
                if step.delay_minutes:
                    scheduled_time += timedelta(minutes=step.delay_minutes)

                deliveries.append(
                    ScenarioDelivery(
                        scenario=scenario,
                        step=step,
                        bot_user=bot_user,
                        run_id=run_id,
                        scheduled_at=scheduled_time,
                        status=ScenarioDelivery.Status.PENDING,
                    )
                )

        ScenarioDelivery.objects.bulk_create(deliveries, batch_size=500)

    return run_id, len(deliveries)


def process_due_deliveries(
    *,
    limit: int = 50,
    log_fn: Optional[Callable[[str], None]] = None,
) -> Tuple[int, int]:
    """
    Отправляет готовые к доставке шаги сценариев.
    Возвращает кортеж (успехов, ошибок).
    """
    now = timezone.now()
    deliveries = ScenarioDelivery.objects.select_related(
        'scenario__bot',
        'step__post',
        'bot_user',
    ).filter(
        status=ScenarioDelivery.Status.PENDING,
        scheduled_at__lte=now,
        scenario__is_active=True,
    ).order_by('scheduled_at')[:limit]

    if not deliveries:
        return 0, 0

    successes = 0
    failures = 0

    for delivery in deliveries:
        bot = delivery.scenario.bot
        post = delivery.step.post
        user = delivery.bot_user

        msg = f"➡️  Отправляем '{post.title}' пользователю {user.telegram_id}"
        if log_fn:
            log_fn(msg)
        else:
            logger.debug(msg)

        result = bot.send_post(user.telegram_id, post)

        with transaction.atomic():
            if result.get('ok'):
                delivery.status = ScenarioDelivery.Status.SENT
                delivery.sent_at = timezone.now()
                delivery.error_message = ''
                delivery.save(update_fields=['status', 'sent_at', 'error_message', 'updated_at'])
                successes += 1
                
                # Записываем статистику отправки
                from botmanager.analytics import record_message_sent
                record_message_sent(bot, count=1)
                
                if log_fn:
                    log_fn("   ✅ Успех")
                else:
                    logger.debug("   ✅ Успех")
            else:
                delivery.status = ScenarioDelivery.Status.FAILED
                delivery.error_message = result.get('description') or result.get('error', 'Неизвестная ошибка')
                delivery.save(update_fields=['status', 'error_message', 'updated_at'])
                failures += 1
                if log_fn:
                    log_fn(f"   ❌ Ошибка: {delivery.error_message}")
                else:
                    logger.warning("Ошибка отправки: %s", delivery.error_message)

    return successes, failures


def start_scenario_worker():
    """
    Запускает фонового воркера, который регулярно отправляет сценарные сообщения.
    """
    global _worker_started

    if _worker_started:
        return

    if not getattr(settings, 'SCENARIO_WORKER_ENABLED', True):
        return

    allowed_commands = getattr(settings, 'SCENARIO_WORKER_COMMANDS', {'runserver'})
    current_command = sys.argv[1] if len(sys.argv) > 1 else ''
    if allowed_commands and current_command not in allowed_commands:
        return

    if settings.DEBUG and os.environ.get('RUN_MAIN') != 'true':
        # Избегаем двойного запуска при autoreload
        return

    interval = getattr(settings, 'SCENARIO_WORKER_INTERVAL', 60)
    batch_size = getattr(settings, 'SCENARIO_WORKER_BATCH_SIZE', 50)

    def loop():
        logger.info(
            "Сценарный воркер запущен (интервал: %s сек, партия: %s)",
            interval,
            batch_size,
        )
        while True:
            try:
                close_old_connections()
                successes, failures = process_due_deliveries(limit=batch_size)
                close_old_connections()
                if successes or failures:
                    logger.info(
                        "Scenario worker: %s отправлено, %s ошибок",
                        successes,
                        failures,
                    )
            except Exception:
                logger.exception("Scenario worker exception")
            time.sleep(interval)

    thread = threading.Thread(target=loop, name='ScenarioWorker', daemon=True)
    thread.start()
    _worker_started = True

