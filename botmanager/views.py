from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from django.views.decorators.http import require_GET
from django.utils import timezone
from django.db.models import Count
from decimal import Decimal
from .models import TelegramBot, BotUser, CRMIntegration, DailyStatistics, UserActivity, KnowledgeBase
from .forms import TelegramBotForm, CRMIntegrationForm
from .bot_polling import polling_manager
from .analytics import (
    get_bot_statistics, 
    get_users_growth_data, 
    get_reactions_data, 
    get_revenue_data,
    get_posts_statistics,
    get_dashboard_summary,
    record_user_subscription,
    record_reaction,
    record_payment,
    record_message_sent,
    recalculate_daily_statistics,
)
import requests
import json

@login_required
def bot_management(request, bot_id):
    bot = get_object_or_404(TelegramBot, pk=bot_id, owner=request.user)
    
    if request.method == 'POST':
        action = request.POST.get('action')
        
        if action == 'set_webhook':
            # Пытаемся установить webhook с информацией о проблемах localhost
            domain = request.get_host()
            protocol = 'https' if request.is_secure() else 'http'
            webhook_url = f"{protocol}://{domain}/webhook/{bot.token}/"
            bot.webhook_url = webhook_url
            bot.save()
            
            result = bot.set_webhook()
            if result.get('ok'):
                if 'localhost' in webhook_url or '127.0.0.1' in webhook_url:
                    messages.warning(request, 
                        '🌐 Webhook установлен, но на localhost не будет работать! '
                        'Telegram требует HTTPS и публичный домен. '
                        'Для тестирования используйте ngrok или разверните на сервере.'
                    )
                else:
                    messages.success(request, '✅ Webhook успешно установлен!')
            else:
                error_msg = result.get('description', 'Unknown error')
                messages.error(request, f'❌ Ошибка установки webhook: {error_msg}')
            
        elif action == 'delete_webhook':
            result = bot.delete_webhook()
            if result.get('ok'):
                bot.webhook_url = None
                bot.save()
                messages.success(request, '✅ Webhook удален!')
            else:
                error_msg = result.get('description', 'Unknown error')
                messages.error(request, f'❌ Ошибка удаления webhook: {error_msg}')
        
        elif action == 'send_test_message':
            # Отправляем тестовое сообщение пользователю, если есть пользователи
            users = BotUser.objects.filter(bot=bot)
            if users.exists():
                sent_count = 0
                error_count = 0
                
                # Отправляем первым 3 пользователям (чтобы не спамить)
                for user in users[:3]:
                    test_result = bot.send_message(
                        chat_id=user.telegram_id,
                        text="🧪 *Тестовое сообщение от Puzzlebot*\n\n"
                             "Это тестовое сообщение для проверки работы бота.\n"
                             "Если вы видите это сообщение, значит система работает корректно! ✅",
                        protect_content=False
                    )
                    
                    if test_result.get('ok'):
                        sent_count += 1
                    else:
                        error_count += 1
                
                if sent_count > 0:
                    messages.success(request, f'✅ Тестовые сообщения отправлены {sent_count} пользователям!')
                if error_count > 0:
                    messages.warning(request, f'⚠️ Не удалось отправить {error_count} пользователям')
            else:
                # Если пользователей нет, показываем инструкцию
                bot_info = bot.get_bot_info()
                if bot_info.get('ok'):
                    bot_username = bot_info['result']['username']
                    messages.info(request, 
                        f'💡 Пользователей нет. Для тестирования:\n'
                        f'1. Найдите бота @{bot_username} в Telegram\n'
                        f'2. Напишите команду /start\n'
                        f'3. Вернитесь и проверьте обновления'
                    )
                else:
                    messages.error(request, '❌ Не удалось получить информацию о боте')
        
        elif action == 'get_updates':
            # Получаем последние обновления
            updates = bot.get_updates()
            if updates and updates.get('ok') and updates['result']:
                update_count = len(updates['result'])
                # Показываем последние сообщения
                recent_messages = []
                for update in updates['result'][-5:]:  # Последние 5
                    if 'message' in update:
                        msg = update['message']
                        user = msg['from']
                        recent_messages.append(
                            f"{user.get('first_name', 'Unknown')}: {msg.get('text', '📎 Медиа')}"
                        )
                
                messages.info(request, 
                    f'📨 Получено {update_count} обновлений\n'
                    f'📝 Последние сообщения:\n' + 
                    '\n'.join([f'• {msg}' for msg in recent_messages[-3:]])
                )
            else:
                messages.info(request, '📭 Нет новых обновлений')
        
        elif action == 'clear_updates':
            # Очищаем очередь обновлений
            try:
                url = f"https://api.telegram.org/bot{bot.token}/getUpdates"
                response = requests.get(url, timeout=10)
                updates = response.json()
                
                if updates.get('ok') and updates['result']:
                    last_update_id = updates['result'][-1]['update_id']
                    # Устанавливаем offset чтобы очистить очередь
                    clear_url = f"https://api.telegram.org/bot{bot.token}/getUpdates?offset={last_update_id + 1}"
                    clear_response = requests.get(clear_url, timeout=5)
                    
                    if clear_response.status_code == 200:
                        messages.success(request, f'✅ Очередь очищена ({len(updates["result"])} сообщений)')
                    else:
                        messages.error(request, '❌ Ошибка при очистке очереди')
                else:
                    messages.info(request, '📭 Очередь уже пуста')
                    
            except Exception as e:
                messages.error(request, f'❌ Ошибка очистки: {str(e)}')
        
        elif action == 'test_bot_connection':
            # Тестируем подключение к боту
            bot_info = bot.get_bot_info()
            if bot_info.get('ok'):
                bot_data = bot_info['result']
                messages.success(request,
                    f'✅ Подключение к боту успешно!\n'
                    f'🤖 Имя: {bot_data["first_name"]}\n'
                    f'🔗 Username: @{bot_data["username"]}\n'
                    f'🆔 ID: {bot_data["id"]}'
                )
            else:
                error_msg = bot_info.get('description', 'Unknown error')
                messages.error(request, f'❌ Ошибка подключения: {error_msg}')
        
        elif action == 'get_bot_info':
            # Получаем детальную информацию о боте
            bot_info = bot.get_bot_info()
            webhook_info = bot.get_updates()
            
            if bot_info.get('ok'):
                info_text = f"🤖 *Информация о боте:*\n"
                info_text += f"• Имя: {bot_info['result']['first_name']}\n"
                info_text += f"• Username: @{bot_info['result']['username']}\n"
                info_text += f"• ID: {bot_info['result']['id']}\n"
                
                if webhook_info and webhook_info.get('ok'):
                    info_text += f"• Сообщений в очереди: {len(webhook_info['result'])}\n"
                
                messages.info(request, info_text)
            else:
                messages.error(request, '❌ Не удалось получить информацию о боте')
        
        elif action == 'start_polling':
            # Запускаем polling для бота
            polling_manager.start_bot(bot)
            messages.success(request, f'✅ Long polling запущен для бота {bot.name}')
        
        elif action == 'stop_polling':
            # Останавливаем polling для бота
            polling_manager.stop_bot(bot.id)
            messages.success(request, f'🛑 Long polling остановлен для бота {bot.name}')
        
        elif action == 'restart_polling':
            # Перезапускаем polling для бота
            polling_manager.restart_bot(bot)
            messages.success(request, f'🔄 Long polling перезапущен для бота {bot.name}')
    
    # Получаем информацию о боте для контекста
    bot_info = bot.get_bot_info()
    users_count = BotUser.objects.filter(bot=bot).count()
    updates = bot.get_updates()
    
    # Форматируем информацию об обновлениях для шаблона
    formatted_updates = []
    if updates and updates.get('ok') and updates['result']:
        for update in updates['result'][-10:]:  # Последние 10 сообщений
            if 'message' in update:
                msg = update['message']
                user = msg['from']
                formatted_updates.append({
                    'type': 'message',
                    'user': {
                        'first_name': user.get('first_name', 'Unknown'),
                        'username': user.get('username'),
                        'id': user.get('id')
                    },
                    'text': msg.get('text', '📎 Медиа-сообщение'),
                    'date': msg.get('date'),
                    'update_id': update['update_id']
                })
            elif 'callback_query' in update:
                callback = update['callback_query']
                user = callback['from']
                formatted_updates.append({
                    'type': 'callback',
                    'user': {
                        'first_name': user.get('first_name', 'Unknown'),
                        'username': user.get('username'),
                        'id': user.get('id')
                    },
                    'data': callback.get('data'),
                    'update_id': update['update_id']
                })
    
    # Получаем список пользователей бота
    bot_users = BotUser.objects.filter(bot=bot).order_by('-last_activity')[:20]
    
    # Статус polling
    polling_status = polling_manager.get_status()
    is_polling_running = bot.id in polling_status and polling_status[bot.id].get('running', False)
    
    context = {
        'bot': bot,
        'bot_info': bot_info,
        'users_count': users_count,
        'updates': formatted_updates,
        'updates_count': len(formatted_updates),
        'bot_users': bot_users,
        'is_polling_running': is_polling_running,
    }
    return render(request, 'botmanager/bot_management.html', context)


@login_required
def bot_users_list(request, bot_id):
    """Список всех пользователей бота"""
    bot = get_object_or_404(TelegramBot, pk=bot_id, owner=request.user)
    users = BotUser.objects.filter(bot=bot).order_by('-last_activity')
    
    return render(request, 'botmanager/bot_users.html', {
        'bot': bot,
        'users': users,
    })


@login_required
def bot_user_delete(request, bot_id, user_id):
    """Удаление пользователя бота"""
    bot = get_object_or_404(TelegramBot, pk=bot_id, owner=request.user)
    bot_user = get_object_or_404(BotUser, pk=user_id, bot=bot)
    
    if request.method == 'POST':
        username = bot_user.username or bot_user.first_name or bot_user.telegram_id
        bot_user.delete()
        messages.success(request, f'✅ Пользователь {username} удалён')
        return redirect('bot_users_list', bot_id=bot.pk)
    
    return render(request, 'botmanager/bot_user_confirm_delete.html', {
        'bot': bot,
        'bot_user': bot_user,
    })


@login_required
def bot_create(request):
    if request.method == 'POST':
        form = TelegramBotForm(request.POST, owner=request.user)
        if form.is_valid():
            bot = form.save()
            messages.success(request, 'Бот успешно создан! Проверьте токен и настройте webhook.')
            return redirect('bot_management', bot_id=bot.pk)
    else:
        form = TelegramBotForm(owner=request.user)

    return render(request, 'botmanager/bot_form.html', {'form': form})


@login_required
def polling_status(request):
    """Статус polling для всех ботов пользователя"""
    bots = TelegramBot.objects.filter(owner=request.user, is_active=True)
    status = polling_manager.get_status()
    
    bots_status = []
    for bot in bots:
        bot_status = status.get(bot.id, {})
        bots_status.append({
            'bot': bot,
            'running': bot_status.get('running', False),
        })
    
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({
            'bots': [
                {'id': b['bot'].id, 'name': b['bot'].name, 'running': b['running']}
                for b in bots_status
            ]
        })
    
    return render(request, 'botmanager/polling_status.html', {
        'bots_status': bots_status,
    })


@login_required
def crm_settings(request):
    from .crm import test_crm_connection, validate_webhook_url, get_lead_sources
    
    integration = CRMIntegration.objects.filter(owner=request.user).first()
    connection_status = None
    lead_sources = {}
    form = CRMIntegrationForm(instance=integration)

    if request.method == 'POST':
        action = request.POST.get('action')
        
        if action == 'test_connection':
            # Тестирование подключения
            if integration and integration.webhook_url:
                success, message = test_crm_connection(integration)
                if success:
                    messages.success(request, f'✅ {message}')
                    connection_status = 'success'
                else:
                    messages.error(request, f'❌ {message}')
                    connection_status = 'error'
            else:
                messages.warning(request, '⚠️ Сначала сохраните webhook URL')
                
        elif action == 'get_sources':
            # Получение источников лидов
            if integration:
                lead_sources = get_lead_sources(integration)
                if lead_sources:
                    sources_list = ', '.join([f"{k}: {v}" for k, v in lead_sources.items()])
                    messages.info(request, f'📋 Доступные источники: {sources_list}')
                else:
                    messages.warning(request, '⚠️ Не удалось получить источники лидов')
        
        else:
            # Сохранение настроек
            form = CRMIntegrationForm(request.POST, instance=integration)
            if form.is_valid():
                # Валидация URL перед сохранением
                webhook_url = form.cleaned_data.get('webhook_url')
                is_valid, validation_msg = validate_webhook_url(webhook_url)
                
                if not is_valid:
                    messages.warning(request, f'⚠️ {validation_msg}')
                
                crm = form.save(commit=False)
                crm.owner = request.user
                crm.save()
                messages.success(request, '✅ Настройки Bitrix24 сохранены.')
                return redirect('crm_settings')

    return render(request, 'botmanager/crm_settings.html', {
        'form': form,
        'integration': integration,
        'connection_status': connection_status,
        'lead_sources': lead_sources,
    })


# ============== НОВЫЕ VIEW ДЛЯ СТАТИСТИКИ ==============

@login_required
def bot_statistics(request, bot_id):
    """
    Страница статистики бота с графиками
    """
    bot = get_object_or_404(TelegramBot, pk=bot_id, owner=request.user)
    
    # Период из параметров (по умолчанию 30 дней)
    days = int(request.GET.get('days', 30))
    
    # Получаем все данные
    stats = get_bot_statistics(bot, days=days)
    users_growth = get_users_growth_data(bot, days=days)
    reactions = get_reactions_data(bot, days=days)
    revenue = get_revenue_data(bot, days=days)
    posts_stats = get_posts_statistics(bot)
    
    context = {
        'bot': bot,
        'stats': stats,
        'users_growth': users_growth,
        'reactions': reactions,
        'revenue': revenue,
        'posts_stats': posts_stats,
        'days': days,
    }
    
    return render(request, 'botmanager/bot_statistics.html', context)


@login_required
@require_GET
def bot_statistics_api(request, bot_id):
    """
    API endpoint для получения статистики в JSON формате
    """
    bot = get_object_or_404(TelegramBot, pk=bot_id, owner=request.user)
    
    days = int(request.GET.get('days', 30))
    data_type = request.GET.get('type', 'overview')
    
    if data_type == 'overview':
        data = get_bot_statistics(bot, days=days)
    elif data_type == 'users':
        data = get_users_growth_data(bot, days=days)
    elif data_type == 'reactions':
        data = get_reactions_data(bot, days=days)
    elif data_type == 'revenue':
        data = get_revenue_data(bot, days=days)
    else:
        data = get_bot_statistics(bot, days=days)
    
    return JsonResponse(data)


@login_required
def recalculate_stats(request, bot_id):
    """
    Пересчёт статистики бота
    """
    bot = get_object_or_404(TelegramBot, pk=bot_id, owner=request.user)
    
    days = int(request.GET.get('days', 30))
    
    try:
        recalculate_daily_statistics(bot, days_back=days)
        messages.success(request, f'✅ Статистика пересчитана за {days} дней')
    except Exception as e:
        messages.error(request, f'❌ Ошибка пересчёта: {str(e)}')
    
    return redirect('bot_statistics', bot_id=bot.id)


# ============== АВТООТВЕТЧИК ==============

@login_required
def bot_ai_settings(request, bot_id):
    """Настройки автоответчика и LLM"""
    from .forms import BotSettingsForm, LLMSettingsForm
    from .models import BotSettings
    
    bot = get_object_or_404(TelegramBot, pk=bot_id, owner=request.user)
    settings, created = BotSettings.objects.get_or_create(bot=bot)
    
    if request.method == 'POST':
        form_type = request.POST.get('form_type')
        
        if form_type == 'general':
            form = BotSettingsForm(request.POST, instance=settings)
            if form.is_valid():
                form.save()
                messages.success(request, '✅ Настройки автоответчика сохранены')
                return redirect('bot_ai_settings', bot_id=bot.id)
        
        elif form_type == 'llm':
            form = LLMSettingsForm(request.POST, instance=settings)
            if form.is_valid():
                form.save()
                messages.success(request, '✅ Настройки LLM сохранены')
                return redirect('bot_ai_settings', bot_id=bot.id)
    
    general_form = BotSettingsForm(instance=settings)
    llm_form = LLMSettingsForm(instance=settings)
    
    # Статистика автоответчика
    from .models import AIResponseLog
    from django.db.models import Count
    from datetime import timedelta
    from django.utils import timezone as tz
    
    last_7_days = tz.now() - timedelta(days=7)
    response_stats = AIResponseLog.objects.filter(
        bot=bot,
        created_at__gte=last_7_days
    ).values('response_source').annotate(
        count=Count('id')
    ).order_by('-count')
    
    total_responses = AIResponseLog.objects.filter(bot=bot).count()
    
    context = {
        'bot': bot,
        'settings': settings,
        'general_form': general_form,
        'llm_form': llm_form,
        'response_stats': response_stats,
        'total_responses': total_responses,
    }
    return render(request, 'botmanager/bot_ai_settings.html', context)


@login_required
def test_llm_connection(request, bot_id):
    """Тестирование подключения к LLM"""
    from .models import BotSettings
    from .llm_provider import get_llm_provider_from_settings
    import json
    
    bot = get_object_or_404(TelegramBot, pk=bot_id, owner=request.user)
    
    if request.method != 'POST':
        return JsonResponse({'error': 'Только POST метод'}, status=405)
    
    settings = BotSettings.objects.filter(bot=bot).first()
    if not settings or not settings.llm_enabled:
        return JsonResponse({'error': 'LLM не включён'}, status=400)
    
    provider = get_llm_provider_from_settings(settings)
    if not provider:
        return JsonResponse({'error': 'Не удалось создать LLM провайдер'}, status=400)
    
    # Тестовый запрос
    test_prompt = request.POST.get('test_prompt', 'Привет! Как дела?')
    
    try:
        response = provider.generate(
            prompt=test_prompt,
            system_prompt=settings.get_effective_system_prompt()
        )
        
        if response:
            return JsonResponse({
                'success': True,
                'response': response.text,
                'model': response.model,
                'tokens': response.tokens_used,
                'provider': response.provider
            })
        else:
            return JsonResponse({'error': 'Пустой ответ от LLM'}, status=500)
            
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@login_required
def knowledge_base_list(request, bot_id):
    """Список записей базы знаний"""
    from .models import KnowledgeBase, KnowledgeBaseCategory
    from django.db.models import Q
    
    bot = get_object_or_404(TelegramBot, pk=bot_id, owner=request.user)
    
    # Фильтрация
    category_id = request.GET.get('category')
    search = request.GET.get('search', '')
    tags = request.GET.get('tags', '')
    
    items = KnowledgeBase.objects.filter(bot=bot).select_related('category')
    
    if category_id:
        items = items.filter(category_id=category_id)
    
    if search:
        items = items.filter(
            Q(question__icontains=search) | 
            Q(keywords__icontains=search)
        )
    
    if tags:
        items = items.filter(tags__icontains=tags)
    
    # Статистика
    total_items = items.count()
    active_items = items.filter(is_active=True).count()
    
    categories = KnowledgeBaseCategory.objects.filter(bot=bot)
    
    context = {
        'bot': bot,
        'items': items,
        'categories': categories,
        'total_items': total_items,
        'active_items': active_items,
        'selected_category': category_id,
        'search': search,
    }
    return render(request, 'botmanager/knowledge_base_list.html', context)


@login_required
def knowledge_base_create(request, bot_id):
    """Создание записи базы знаний"""
    from .forms import KnowledgeBaseForm
    from .models import KnowledgeBase
    
    bot = get_object_or_404(TelegramBot, pk=bot_id, owner=request.user)
    
    if request.method == 'POST':
        form = KnowledgeBaseForm(request.POST, bot=bot)
        if form.is_valid():
            item = form.save(commit=False)
            item.bot = bot
            item.save()
            messages.success(request, '✅ Запись создана')
            return redirect('knowledge_base_list', bot_id=bot.id)
    else:
        form = KnowledgeBaseForm(bot=bot)
    
    context = {
        'bot': bot,
        'form': form,
        'is_edit': False,
    }
    return render(request, 'botmanager/knowledge_base_form.html', context)


@login_required
def knowledge_base_edit(request, bot_id, item_id):
    """Редактирование записи базы знаний"""
    from .forms import KnowledgeBaseForm
    
    bot = get_object_or_404(TelegramBot, pk=bot_id, owner=request.user)
    item = get_object_or_404(KnowledgeBase, pk=item_id, bot=bot)
    
    if request.method == 'POST':
        form = KnowledgeBaseForm(request.POST, instance=item, bot=bot)
        if form.is_valid():
            form.save()
            messages.success(request, '✅ Запись обновлена')
            return redirect('knowledge_base_list', bot_id=bot.id)
    else:
        form = KnowledgeBaseForm(instance=item, bot=bot)
    
    context = {
        'bot': bot,
        'form': form,
        'item': item,
        'is_edit': True,
    }
    return render(request, 'botmanager/knowledge_base_form.html', context)


@login_required
def knowledge_base_delete(request, bot_id, item_id):
    """Удаление записи базы знаний"""
    bot = get_object_or_404(TelegramBot, pk=bot_id, owner=request.user)
    item = get_object_or_404(KnowledgeBase, pk=item_id, bot=bot)
    
    if request.method == 'POST':
        question = item.question[:50]
        item.delete()
        messages.success(request, f'✅ Запись "{question}" удалена')
        return redirect('knowledge_base_list', bot_id=bot.id)
    
    context = {
        'bot': bot,
        'item': item,
    }
    return render(request, 'botmanager/knowledge_base_confirm_delete.html', context)


@login_required
def knowledge_base_test(request, bot_id):
    """Тестирование базы знаний"""
    from .ai_responder import AIResponder
    
    bot = get_object_or_404(TelegramBot, pk=bot_id, owner=request.user)
    
    if request.method == 'POST':
        test_message = request.POST.get('test_message', '')
        
        if test_message:
            # Создаём временного пользователя для теста
            from .models import BotUser
            test_user, _ = BotUser.objects.get_or_create(
                bot=bot,
                telegram_id=999999999,
                defaults={'first_name': 'Тест'}
            )
            
            responder = AIResponder(bot)
            response, knowledge, source = responder.generate_response(test_user, test_message)
            
            return JsonResponse({
                'response': response,
                'source': source,
                'matched_question': knowledge.question if knowledge else None,
                'confidence': None
            })
    
    return JsonResponse({'error': 'Требуется POST запрос'}, status=405)


@login_required
def knowledge_category_list(request, bot_id):
    """Список категорий базы знаний"""
    from .models import KnowledgeBaseCategory
    
    bot = get_object_or_404(TelegramBot, pk=bot_id, owner=request.user)
    categories = KnowledgeBaseCategory.objects.filter(bot=bot).annotate(
        items_count=Count('items')
    ).order_by('order', 'name')
    
    context = {
        'bot': bot,
        'categories': categories,
    }
    return render(request, 'botmanager/knowledge_category_list.html', context)


@login_required
def ai_response_logs(request, bot_id):
    """Логи ответов автоответчика"""
    from .models import AIResponseLog
    from django.core.paginator import Paginator
    
    bot = get_object_or_404(TelegramBot, pk=bot_id, owner=request.user)
    
    logs = AIResponseLog.objects.filter(bot=bot).select_related('bot_user').order_by('-created_at')
    
    # Пагинация
    paginator = Paginator(logs, 50)
    page = request.GET.get('page', 1)
    logs_page = paginator.get_page(page)
    
    context = {
        'bot': bot,
        'logs': logs_page,
    }
    return render(request, 'botmanager/ai_response_logs.html', context)


@login_required
def knowledge_base_export(request, bot_id):
    """Экспорт базы знаний"""
    from django.http import HttpResponse
    import json
    from django.core.serializers.json import DjangoJSONEncoder
    
    bot = get_object_or_404(TelegramBot, pk=bot_id, owner=request.user)
    
    # Получаем данные
    categories = KnowledgeBaseCategory.objects.filter(bot=bot)
    knowledge_items = KnowledgeBase.objects.filter(bot=bot).select_related('category')
    
    data = {
        'bot': {
            'id': bot.id,
            'name': bot.name,
            'token': bot.token,
        },
        'categories': [
            {
                'id': cat.id,
                'name': cat.name,
                'description': cat.description,
                'order': cat.order,
            }
            for cat in categories
        ],
        'knowledge_items': [
            {
                'id': item.id,
                'category_id': item.category_id,
                'question': item.question,
                'keywords': item.keywords,
                'answer': item.answer,
                'answer_variant_b': item.answer_variant_b,
                'priority': item.priority,
                'is_active': item.is_active,
                'exact_match': item.exact_match,
                'tags': item.tags,
                'ab_test_enabled': item.ab_test_enabled,
                'use_count': item.use_count,
                'variant_a_count': item.variant_a_count,
                'variant_b_count': item.variant_b_count,
                'created_at': item.created_at.isoformat(),
                'updated_at': item.updated_at.isoformat(),
            }
            for item in knowledge_items
        ]
    }
    
    # Создаём JSON ответ
    response = HttpResponse(
        json.dumps(data, ensure_ascii=False, indent=2, cls=DjangoJSONEncoder),
        content_type='application/json'
    )
    response['Content-Disposition'] = f'attachment; filename="knowledge_base_bot_{bot.id}.json"'
    
    return response


@login_required
def knowledge_base_import(request, bot_id):
    """Импорт базы знаний"""
    from .forms import KnowledgeBaseImportForm
    
    bot = get_object_or_404(TelegramBot, pk=bot_id, owner=request.user)
    
    if request.method == 'POST':
        form = KnowledgeBaseImportForm(request.POST, request.FILES, bot=bot)
        if form.is_valid():
            try:
                import_count = form.save()
                messages.success(request, f'✅ Импортировано {import_count} записей')
                return redirect('knowledge_base_list', bot_id=bot.id)
            except Exception as e:
                messages.error(request, f'❌ Ошибка импорта: {str(e)}')
    else:
        form = KnowledgeBaseImportForm(bot=bot)
    
    context = {
        'bot': bot,
        'form': form,
    }
    return render(request, 'botmanager/knowledge_base_import.html', context)