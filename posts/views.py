from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.contrib.auth import logout
from django.db.models import Count, Max, Q
from django.conf import settings

from .models import Post, Scenario, ScenarioDelivery
from botmanager.models import TelegramBot, BotUser
from .forms import PostForm, ButtonFormSet, ScenarioForm, ScenarioStepFormSet
from .services import schedule_scenario_for_users
import json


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
    
    print(f"Bots count: {bots.count()}")
    print(f"Posts count: {posts.count()}")
    print(f"Scenarios count: {scenarios.count()}")
    
    context = {
        'bots': bots,
        'posts': posts,
        'scenarios': scenarios,
    }
    return render(request, 'posts/dashboard.html', context)

@login_required
def post_create(request):
    if request.method == 'POST':
        form = PostForm(request.POST, request.FILES, user=request.user)
        if form.is_valid():
            post = form.save()
            messages.success(request, 'Пост успешно создан!')
            return redirect('post_edit', pk=post.pk)
    else:
        form = PostForm(user=request.user)
    
    return render(request, 'posts/post_form.html', {'form': form})

@login_required
def post_edit(request, pk):
    post = get_object_or_404(Post, pk=pk, bot__owner=request.user)
    
    if request.method == 'POST':
        form = PostForm(request.POST, request.FILES, instance=post, user=request.user)
        formset = ButtonFormSet(request.POST, instance=post)
        
        if form.is_valid() and formset.is_valid():
            form.save()
            formset.save()
            messages.success(request, 'Пост успешно обновлен!')
            return redirect('dashboard')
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
    post = get_object_or_404(Post, pk=pk, bot__owner=request.user)
    bot = post.bot
    
    if request.method == 'POST':
        # Получаем всех пользователей бота
        users = BotUser.objects.filter(bot=bot)
        sent_count = 0
        error_count = 0
        
        # Отправляем пост каждому пользователю
        for user in users:
            result = bot.send_post(user.telegram_id, post)
            if result.get('ok'):
                sent_count += 1
            else:
                error_count += 1
                # Логируем ошибки
                print(f"Error sending to {user.telegram_id}: {result.get('error')}")
        
        if sent_count > 0:
            messages.success(request, f'Пост отправлен {sent_count} пользователям!')
        if error_count > 0:
            messages.warning(request, f'Не удалось отправить {error_count} пользователям')
        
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