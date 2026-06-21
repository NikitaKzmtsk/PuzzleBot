from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.contrib.auth import logout, login
from django.contrib.auth.forms import UserCreationForm
from django.db.models import Count, Max, Q
from django.conf import settings

from .models import Post, Scenario, ScenarioDelivery
from botmanager.models import TelegramBot, BotUser
from .forms import PostForm, ButtonFormSet, ScenarioForm, ScenarioStepFormSet
from .services import schedule_scenario_for_users
from botmanager.analytics import get_dashboard_summary
import json


def register(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    
    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, f'Добро пожаловать, {user.username}! Аккаунт успешно создан.')
            return redirect('dashboard')
    else:
        form = UserCreationForm()
    
    return render(request, 'registration/register.html', {'form': form})


@login_required
def dashboard(request):
    print("=== DASHBOARD VIEW ===")
    print(f"User: {request.user}")
    
    bots = TelegramBot.objects.filter(owner=request.user)
    posts = Post.objects.filter(bot__owner=request.user)
    scenarios = Scenario.objects.filter(bot__owner=request.user).annotate(
        steps_count=Count('steps', distinct=True),
        pending_deliveries=Count(
            'deliveries',
            filter=Q(deliveries__status=ScenarioDelivery.Status.PENDING),
            distinct=True,
        ),
        last_sent=Max('deliveries__sent_at'),
    )
    
    # Получаем сводную статистику
    summary = get_dashboard_summary(request.user)
    
    print(f"Bots count: {bots.count()}")
    print(f"Posts count: {posts.count()}")
    print(f"Scenarios count: {scenarios.count()}")
    
    context = {
        'bots': bots,
        'posts': posts,
        'scenarios': scenarios,
        'summary': summary,
    }
    return render(request, 'posts/dashboard.html', context)

@login_required
def post_create(request):
    if request.method == 'POST':
        form = PostForm(request.POST, request.FILES, user=request.user)
        
        # Отладка: выводим что пришло в request.FILES
        print("=== POST CREATE DEBUG ===")
        print(f"request.FILES keys: {list(request.FILES.keys())}")
        print(f"images count: {len(request.FILES.getlist('images'))}")
        print(f"videos count: {len(request.FILES.getlist('videos'))}")
        print(f"documents count: {len(request.FILES.getlist('documents'))}")
        
        if form.is_valid():
            post = form.save()
            
            # Обработка множественных файлов напрямую из request.FILES
            from .models import PostMedia
            order = 0
            total_files = 0
            
            # Обработка изображений
            images = request.FILES.getlist('images')
            print(f"Processing {len(images)} images")
            for img in images[:10]:  # Максимум 10 файлов
                print(f"Creating PostMedia for image: {img.name}")
                PostMedia.objects.create(
                    post=post,
                    media_type='image',
                    file=img,
                    order=order
                )
                order += 1
                total_files += 1
            
            # Обработка видео
            videos = request.FILES.getlist('videos')
            print(f"Processing {len(videos)} videos")
            for video in videos[:10]:
                print(f"Creating PostMedia for video: {video.name}")
                PostMedia.objects.create(
                    post=post,
                    media_type='video',
                    file=video,
                    order=order
                )
                order += 1
                total_files += 1
            
            # Обработка документов
            documents = request.FILES.getlist('documents')
            print(f"Processing {len(documents)} documents")
            for doc in documents[:10]:
                print(f"Creating PostMedia for document: {doc.name}")
                PostMedia.objects.create(
                    post=post,
                    media_type='document',
                    file=doc,
                    order=order
                )
                order += 1
                total_files += 1
            
            print(f"Total files created: {total_files}")
            
            if total_files > 0:
                messages.success(request, f'Пост успешно создан! Загружено {total_files} файлов.')
            else:
                messages.success(request, 'Пост успешно создан!')
            return redirect('post_edit', pk=post.pk)
        else:
            print(f"Form errors: {form.errors}")
    else:
        form = PostForm(user=request.user)
    
    return render(request, 'posts/post_form.html', {'form': form})

@login_required
def post_edit(request, pk):
    post = get_object_or_404(Post, pk=pk, bot__owner=request.user)
    
    if request.method == 'POST':
        form = PostForm(request.POST, request.FILES, instance=post, user=request.user)
        formset = ButtonFormSet(request.POST, instance=post)
        
        # Отладка
        print("=== POST EDIT DEBUG ===")
        print(f"request.FILES keys: {list(request.FILES.keys())}")
        print(f"images count: {len(request.FILES.getlist('images'))}")
        print(f"videos count: {len(request.FILES.getlist('videos'))}")
        print(f"documents count: {len(request.FILES.getlist('documents'))}")
        
        if form.is_valid() and formset.is_valid():
            form.save()
            formset.save()
            
            # Обработка новых медиа-файлов
            from .models import PostMedia
            order = post.media_files.count()  # Продолжаем нумерацию
            total_new_files = 0
            
            # Обработка изображений
            images = request.FILES.getlist('images')
            for img in images[:10]:
                PostMedia.objects.create(
                    post=post,
                    media_type='image',
                    file=img,
                    order=order
                )
                order += 1
                total_new_files += 1
            
            # Обработка видео
            videos = request.FILES.getlist('videos')
            for video in videos[:10]:
                PostMedia.objects.create(
                    post=post,
                    media_type='video',
                    file=video,
                    order=order
                )
                order += 1
                total_new_files += 1
            
            # Обработка документов
            documents = request.FILES.getlist('documents')
            for doc in documents[:10]:
                PostMedia.objects.create(
                    post=post,
                    media_type='document',
                    file=doc,
                    order=order
                )
                order += 1
                total_new_files += 1
            
            if total_new_files > 0:
                messages.success(request, f'Пост обновлен! Добавлено {total_new_files} новых файлов.')
            else:
                messages.success(request, 'Пост успешно обновлен!')
            return redirect('dashboard')
        else:
            print(f"Form errors: {form.errors}")
            print(f"Formset errors: {formset.errors}")
    else:
        form = PostForm(instance=post, user=request.user)
        formset = ButtonFormSet(instance=post)
    
    return render(request, 'posts/post_edit.html', {
        'form': form,
        'formset': formset,
        'post': post,
    })


@login_required
def post_delete(request, pk):
    post = get_object_or_404(Post, pk=pk, bot__owner=request.user)

    if request.method == 'POST':
        title = post.title
        post.delete()
        messages.success(request, f"Пост «{title}» удалён.")
        return redirect('dashboard')

    return render(request, 'posts/post_confirm_delete.html', {'post': post})

@login_required
def send_post(request, pk):
    post = get_object_or_404(Post, pk=pk, bot__owner=request.user)
    bot = post.bot
    
    # Получаем список пользователей бота
    users = BotUser.objects.filter(bot=bot)
    
    context = {
        'post': post,
        'bot': bot,
        'users_count': users.count(),
    }
    return render(request, 'posts/send_post.html', context)

@login_required
def send_post_confirm(request, pk):
    from botmanager.analytics import record_message_sent
    import logging
    
    logger = logging.getLogger(__name__)
    
    post = get_object_or_404(Post, pk=pk, bot__owner=request.user)
    bot = post.bot
    
    if request.method == 'POST':
        # Получаем всех пользователей бота
        users = BotUser.objects.filter(bot=bot)
        
        if users.count() == 0:
            messages.error(request, 'У бота нет подписчиков! Напишите боту /start в Telegram, чтобы добавить себя как пользователя.')
            return redirect('dashboard')
        
        sent_count = 0
        error_count = 0
        errors_detail = []
        
        logger.info(f"=== SENDING POST #{post.id} ===")
        logger.info(f"Post title: {post.title}")
        logger.info(f"Bot: {bot.name}")
        logger.info(f"Users count: {users.count()}")
        logger.info(f"Media files count: {post.media_files.count()}")
        
        # Отправляем пост каждому пользователю
        for user in users:
            logger.info(f"Sending to user {user.telegram_id}...")
            result = bot.send_post(user.telegram_id, post)
            logger.info(f"Result: {result}")
            
            if result.get('ok'):
                sent_count += 1
                # Записываем статистику отправки
                record_message_sent(bot, count=1)
            else:
                error_count += 1
                error_msg = result.get('description', result.get('error', 'Unknown error'))
                
                # Специальная обработка ошибки "chat not found"
                if 'chat not found' in error_msg.lower():
                    error_msg = f"Пользователь {user.telegram_id} не найден (возможно, удалил бота или это тестовый ID)"
                
                errors_detail.append(f"• {user.telegram_id}: {error_msg}")
                logger.error(f"Error sending to {user.telegram_id}: {error_msg}")
                print(f"Error sending to {user.telegram_id}: {error_msg}")
        
        if sent_count > 0:
            messages.success(request, f'Пост отправлен {sent_count} пользователям!')
        if error_count > 0:
            error_details = '<br>'.join(errors_detail[:5])  # Показываем первые 5 ошибок
            messages.error(request, f'Не удалось отправить {error_count} пользователям:<br>{error_details}')
        
        return redirect('dashboard')
    
    return redirect('send_post', pk=pk)

@login_required
def bot_management(request, bot_id):
    bot = get_object_or_404(TelegramBot, pk=bot_id, owner=request.user)
    
    if request.method == 'POST':
        action = request.POST.get('action')
        
        if action == 'set_webhook':
            # Устанавливаем webhook URL
            domain = request.get_host()
            webhook_url = f"https://{domain}/webhook/{bot.token}/"
            bot.webhook_url = webhook_url
            bot.save()
            
            result = bot.set_webhook()
            if result.get('ok'):
                messages.success(request, 'Webhook успешно установлен!')
            else:
                messages.error(request, f'Ошибка установки webhook: {result.get("error")}')
        
        elif action == 'delete_webhook':
            result = bot.delete_webhook()
            if result.get('ok'):
                bot.webhook_url = None
                bot.save()
                messages.success(request, 'Webhook удален!')
            else:
                messages.error(request, f'Ошибка удаления webhook: {result.get("error")}')
    
    # Получаем информацию о боте
    bot_info = bot.get_bot_info()
    users_count = BotUser.objects.filter(bot=bot).count()
    updates = bot.get_updates()
    
    context = {
        'bot': bot,
        'bot_info': bot_info,
        'users_count': users_count,
        'updates': updates,
    }
    return render(request, 'botmanager/bot_management.html', context)

@login_required
def scenario_create(request):
    user_bots = TelegramBot.objects.filter(owner=request.user)
    formset_prefix = 'steps'
    
    if not user_bots.exists():
        messages.error(request, 'Сначала создайте бота в админ-панели!')
        return redirect('dashboard')
    
    if request.method == 'POST':
        form = ScenarioForm(request.POST, user=request.user)
        formset = ScenarioStepFormSet(
            request.POST,
            instance=Scenario(),
            prefix=formset_prefix,
            form_kwargs={'user': request.user},
        )
        if form.is_valid() and formset.is_valid():
            scenario = form.save()
            formset.instance = scenario
            formset.save()
            messages.success(request, 'Сценарий успешно создан!')
            return redirect('dashboard')
    else:
        form = ScenarioForm(user=request.user)
        formset = ScenarioStepFormSet(
            instance=Scenario(),
            prefix=formset_prefix,
            form_kwargs={'user': request.user},
        )
    
    return render(request, 'posts/scenario_form.html', {
        'form': form,
        'formset': formset,
        'is_edit': False,
        'scenario': None,
    })


@login_required
def scenario_edit(request, pk):
    scenario = get_object_or_404(Scenario, pk=pk, bot__owner=request.user)
    formset_prefix = 'steps'
    
    if request.method == 'POST':
        form = ScenarioForm(request.POST, instance=scenario, user=request.user)
        formset = ScenarioStepFormSet(
            request.POST,
            instance=scenario,
            prefix=formset_prefix,
            form_kwargs={'user': request.user},
        )
        if form.is_valid() and formset.is_valid():
            form.save()
            formset.save()
            cleared = scenario.deliveries.filter(status=ScenarioDelivery.Status.PENDING).delete()
            if cleared[0]:
                messages.info(request, f'Очищено {cleared[0]} незавершённых отправок. Не забудьте перезапустить сценарий.')
            messages.success(request, 'Сценарий обновлён!')
            return redirect('dashboard')
    else:
        form = ScenarioForm(instance=scenario, user=request.user)
        formset = ScenarioStepFormSet(
            instance=scenario,
            prefix=formset_prefix,
            form_kwargs={'user': request.user},
        )
    
    return render(request, 'posts/scenario_form.html', {
        'form': form,
        'formset': formset,
        'scenario': scenario,
        'is_edit': True,
    })


@login_required
def scenario_start(request, pk):
    scenario = get_object_or_404(Scenario, pk=pk, bot__owner=request.user)
    steps = scenario.steps.order_by('order')
    users = BotUser.objects.filter(bot=scenario.bot).order_by('created_at')
    pending_count = scenario.deliveries.filter(status=ScenarioDelivery.Status.PENDING).count()
    total_users = users.count()
    steps_count = steps.count()
    max_recipients_value = total_users if total_users else 0

    if request.method == 'POST':
        if not scenario.is_active:
            messages.error(request, 'Сценарий выключен. Включите его перед запуском.')
            return redirect('dashboard')

        if total_users == 0:
            messages.error(request, 'Нет подписчиков у бота. Напишите боту /start, чтобы добавить хотя бы одного пользователя.')
            return redirect('dashboard')

        try:
            requested_limit = int(request.POST.get('max_recipients', total_users))
        except (TypeError, ValueError):
            requested_limit = total_users

        max_recipients_value = max(1, min(requested_limit, total_users))
        selected_users = list(users[:max_recipients_value])

        try:
            run_id, total = schedule_scenario_for_users(
                scenario,
                selected_users,
                replace_existing=True,
            )
        except ValueError as exc:
            messages.error(request, str(exc))
        else:
            messages.success(
                request,
                (
                    f'Сценарий поставлен в очередь: {max_recipients_value} получатель(ей) × {steps_count} шаг(ов) '
                    f'= {total} сообщений. ID запуска: {run_id}'
                ),
            )

        return redirect('dashboard')

    context = {
        'scenario': scenario,
        'steps': steps,
        'users_count': total_users,
        'pending_count': pending_count,
        'worker_interval': getattr(settings, 'SCENARIO_WORKER_INTERVAL', 60),
        'max_recipients_value': max_recipients_value,
        'steps_count': steps_count,
    }
    return render(request, 'posts/scenario_start.html', context)


@login_required
def scenario_delete(request, pk):
    scenario = get_object_or_404(Scenario, pk=pk, bot__owner=request.user)
    pending_deliveries = scenario.deliveries.filter(status=ScenarioDelivery.Status.PENDING).count()

    if request.method == 'POST':
        name = scenario.name
        scenario.delete()
        messages.success(request, f"Сценарий «{name}» удалён.")
        return redirect('dashboard')

    context = {
        'scenario': scenario,
        'pending_deliveries': pending_deliveries,
    }
    return render(request, 'posts/scenario_confirm_delete.html', context)


def logout_view(request):
    logout(request)
    messages.info(request, 'Вы вышли из Puzzlebot.')
    return redirect('login')


@login_required
def delete_media(request, media_id):
    """Удаление медиа-файла"""
    from django.http import JsonResponse
    from .models import PostMedia
    
    try:
        media = get_object_or_404(PostMedia, pk=media_id, post__bot__owner=request.user)
        media.delete()
        return JsonResponse({'success': True})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)})