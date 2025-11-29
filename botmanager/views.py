from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from .models import TelegramBot, BotUser, CRMIntegration
from .forms import TelegramBotForm, CRMIntegrationForm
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
    
    context = {
        'bot': bot,
        'bot_info': bot_info,
        'users_count': users_count,
        'updates': formatted_updates,
        'updates_count': len(formatted_updates),
    }
    return render(request, 'botmanager/bot_management.html', context)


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
def crm_settings(request):
    integration = CRMIntegration.objects.filter(owner=request.user).first()

    if request.method == 'POST':
        form = CRMIntegrationForm(request.POST, instance=integration)
        if form.is_valid():
            crm = form.save(commit=False)
            crm.owner = request.user
            crm.save()
            messages.success(request, 'Настройки Bitrix24 сохранены.')
            return redirect('crm_settings')
    else:
        form = CRMIntegrationForm(instance=integration)

    return render(request, 'botmanager/crm_settings.html', {
        'form': form,
        'integration': integration,
    })