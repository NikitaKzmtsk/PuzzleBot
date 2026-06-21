"""
Модуль аналитики и статистики для Puzzlebot
"""
from datetime import date, datetime, timedelta
from decimal import Decimal
from django.db.models import Count, Sum, F, Q
from django.db.models.functions import TruncDate, TruncMonth
from django.utils import timezone
from django.contrib.auth.models import User

from .models import TelegramBot, BotUser, DailyStatistics, UserActivity


def get_or_create_daily_stat(bot, stat_date=None):
    """Получает или создаёт запись ежедневной статистики"""
    if stat_date is None:
        stat_date = date.today()
    
    stat, created = DailyStatistics.objects.get_or_create(
        bot=bot,
        date=stat_date
    )
    return stat


def record_user_subscription(bot_user):
    """Записывает событие подписки пользователя"""
    # Создаём запись активности
    UserActivity.objects.create(
        bot=bot_user.bot,
        bot_user=bot_user,
        activity_type='subscription'
    )
    
    # Обновляем ежедневную статистику
    stat = get_or_create_daily_stat(bot_user.bot)
    stat.new_users = F('new_users') + 1
    stat.total_users = BotUser.objects.filter(bot=bot_user.bot).count()
    stat.save(update_fields=['new_users', 'total_users'])


def record_reaction(bot_user, button):
    """Записывает событие реакции"""
    from posts.models import Post
    
    UserActivity.objects.create(
        bot=bot_user.bot,
        bot_user=bot_user,
        activity_type='reaction',
        post_id=button.post.id if hasattr(button, 'post') else None,
        metadata={'button_text': button.text, 'button_id': button.id}
    )
    
    # Обновляем ежедневную статистику
    stat = get_or_create_daily_stat(bot_user.bot)
    stat.total_reactions = F('total_reactions') + 1
    stat.save(update_fields=['total_reactions'])


def record_payment(bot_user, amount, currency, payment_id=None):
    """Записывает событие платежа"""
    UserActivity.objects.create(
        bot=bot_user.bot,
        bot_user=bot_user,
        activity_type='payment',
        amount=amount,
        currency=currency,
        metadata={'payment_id': payment_id} if payment_id else {}
    )
    
    # Обновляем ежедневную статистику
    stat = get_or_create_daily_stat(bot_user.bot)
    stat.total_payments = F('total_payments') + 1
    
    # Добавляем сумму к доходу (теперь все в Stars)
    amount_decimal = Decimal(str(amount))
    stat.total_revenue = F('total_revenue') + amount_decimal
    
    stat.save(update_fields=['total_payments', 'total_revenue'])


def record_message_sent(bot, count=1):
    """Записывает отправку сообщений"""
    stat = get_or_create_daily_stat(bot)
    stat.messages_sent = F('messages_sent') + count
    stat.save(update_fields=['messages_sent'])


def get_bot_statistics(bot, days=30):
    """
    Получает статистику по боту за период
    
    Возвращает словарь с:
    - total_users: всего пользователей
    - new_users_period: новых за период
    - total_reactions: всего реакций
    - total_revenue: общий доход
    - daily_stats: список ежедневной статистики
    """
    end_date = date.today()
    start_date = end_date - timedelta(days=days)
    
    # Получаем ежедневную статистику
    daily_stats = DailyStatistics.objects.filter(
        bot=bot,
        date__gte=start_date,
        date__lte=end_date
    ).order_by('date')
    
    # Агрегируем данные за период
    totals = daily_stats.aggregate(
        total_new_users=Sum('new_users'),
        total_reactions=Sum('total_reactions'),
        total_payments=Sum('total_payments'),
        total_revenue=Sum('total_revenue'),
        total_messages=Sum('messages_sent'),
    )
    
    # Текущее количество пользователей
    total_users = BotUser.objects.filter(bot=bot).count()
    
    # Получаем данные о реакциях напрямую из модели
    from posts.models import Reaction
    reactions_in_period = Reaction.objects.filter(
        button__post__bot=bot,
        created_at__date__gte=start_date,
        created_at__date__lte=end_date
    ).count()
    
    # Данные о платежах
    from posts.models import Payment
    payments_in_period = Payment.objects.filter(
        bot_user__bot=bot,
        status=Payment.Status.COMPLETED,
        completed_at__date__gte=start_date,
        completed_at__date__lte=end_date
    )
    
    payments_total = payments_in_period.aggregate(
        total=Sum('amount')
    )['total'] or Decimal('0')
    
    return {
        'total_users': total_users,
        'new_users_period': totals['total_new_users'] or 0,
        'total_reactions': reactions_in_period,
        'total_payments': totals['total_payments'] or 0,
        'total_revenue': payments_total,
        'messages_sent': totals['total_messages'] or 0,
        'daily_stats': list(daily_stats),
        'period_days': days,
    }


def get_users_growth_data(bot, days=30):
    """
    Получает данные о росте подписчиков для графиков
    
    Возвращает:
    - labels: список дат
    - new_users: список новых пользователей по дням
    - total_users: кумулятивный список общего количества
    """
    end_date = date.today()
    start_date = end_date - timedelta(days=days)
    
    # Получаем статистику по дням
    daily_stats = DailyStatistics.objects.filter(
        bot=bot,
        date__gte=start_date,
        date__lte=end_date
    ).order_by('date').values('date', 'new_users', 'total_users')
    
    # Создаём словарь для быстрого доступа
    stats_dict = {stat['date']: stat for stat in daily_stats}
    
    # Заполняем данными все дни периода
    labels = []
    new_users = []
    total_users = []
    
    current_date = start_date
    running_total = 0
    
    while current_date <= end_date:
        labels.append(current_date.strftime('%d.%m'))
        
        if current_date in stats_dict:
            new_users.append(stats_dict[current_date]['new_users'] or 0)
            running_total = stats_dict[current_date]['total_users'] or running_total
            total_users.append(running_total)
        else:
            new_users.append(0)
            total_users.append(running_total)
        
        current_date += timedelta(days=1)
    
    return {
        'labels': labels,
        'new_users': new_users,
        'total_users': total_users,
    }


def get_reactions_data(bot, days=30):
    """
    Получает данные о реакциях для графиков
    """
    from posts.models import Reaction
    
    end_date = date.today()
    start_date = end_date - timedelta(days=days)
    
    # Группируем реакции по дням
    reactions_by_day = Reaction.objects.filter(
        button__post__bot=bot,
        created_at__date__gte=start_date,
        created_at__date__lte=end_date
    ).annotate(
        day=TruncDate('created_at')
    ).values('day').annotate(
        count=Count('id')
    ).order_by('day')
    
    # Создаём словарь
    reactions_dict = {r['day']: r['count'] for r in reactions_by_day}
    
    # Заполняем все дни
    labels = []
    data = []
    
    current_date = start_date
    while current_date <= end_date:
        labels.append(current_date.strftime('%d.%m'))
        data.append(reactions_dict.get(current_date, 0))
        current_date += timedelta(days=1)
    
    return {
        'labels': labels,
        'reactions': data,
    }


def get_revenue_data(bot, days=30):
    """
    Получает данные о доходах для графиков
    """
    from posts.models import Payment
    
    end_date = date.today()
    start_date = end_date - timedelta(days=days)
    
    # Группируем платежи по дням
    payments_by_day = Payment.objects.filter(
        bot_user__bot=bot,
        status=Payment.Status.COMPLETED,
        completed_at__date__gte=start_date,
        completed_at__date__lte=end_date
    ).annotate(
        day=TruncDate('completed_at')
    ).values('day').annotate(
        total=Sum('amount'),
        count=Count('id')
    ).order_by('day')
    
    # Создаём словарь
    payments_dict = {p['day']: p for p in payments_by_day}
    
    # Заполняем все дни
    labels = []
    revenue = []
    payments_count = []
    
    current_date = start_date
    while current_date <= end_date:
        labels.append(current_date.strftime('%d.%m'))
        day_data = payments_dict.get(current_date, {})
        revenue.append(float(day_data.get('total', 0)))
        payments_count.append(day_data.get('count', 0))
        current_date += timedelta(days=1)
    
    return {
        'labels': labels,
        'revenue': revenue,
        'payments_count': payments_count,
    }


def get_posts_statistics(bot):
    """
    Получает статистику по постам бота
    """
    from posts.models import Post, Reaction
    
    posts = Post.objects.filter(bot=bot).annotate(
        reactions_count=Count('buttons__reactions', distinct=True)
    ).order_by('-created_at')[:20]
    
    posts_data = []
    for post in posts:
        posts_data.append({
            'id': post.id,
            'title': post.title,
            'created_at': post.created_at,
            'reactions': post.reactions_count,
            'prevent_forwarding': post.prevent_forwarding,
        })
    
    return posts_data


def get_top_posts_by_reactions(bot, limit=10):
    """
    Получает топ постов по реакциям
    """
    from posts.models import Post
    
    posts = Post.objects.filter(bot=bot).annotate(
        reactions_count=Count('buttons__reactions')
    ).order_by('-reactions_count')[:limit]
    
    return [
        {
            'title': post.title,
            'reactions': post.reactions_count,
        }
        for post in posts
    ]


def get_dashboard_summary(user):
    """
    Получает сводную статистику для дашборда пользователя
    """
    bots = TelegramBot.objects.filter(owner=user)
    
    total_users = BotUser.objects.filter(bot__owner=user).count()
    
    from posts.models import Payment, Reaction
    
    total_reactions = Reaction.objects.filter(
        button__post__bot__owner=user
    ).count()
    
    total_revenue = Payment.objects.filter(
        bot_user__bot__owner=user,
        status=Payment.Status.COMPLETED
    ).aggregate(total=Sum('amount'))['total'] or Decimal('0')
    
    total_payments = Payment.objects.filter(
        bot_user__bot__owner=user,
        status=Payment.Status.COMPLETED
    ).count()
    
    return {
        'bots_count': bots.count(),
        'total_users': total_users,
        'total_reactions': total_reactions,
        'total_revenue': total_revenue,
        'total_payments': total_payments,
    }


def recalculate_daily_statistics(bot, days_back=30):
    """
    Пересчитывает ежедневную статистику (для исправления или начального заполнения)
    """
    from posts.models import Reaction, Payment
    
    end_date = date.today()
    start_date = end_date - timedelta(days=days_back)
    
    for i in range(days_back + 1):
        current_date = start_date + timedelta(days=i)
        
        # Новые пользователи за день
        new_users = BotUser.objects.filter(
            bot=bot,
            created_at__date=current_date
        ).count()
        
        # Всего пользователей на конец дня
        total_users = BotUser.objects.filter(
            bot=bot,
            created_at__date__lte=current_date
        ).count()
        
        # Реакции за день
        reactions = Reaction.objects.filter(
            button__post__bot=bot,
            created_at__date=current_date
        ).count()
        
        # Платежи за день
        day_payments = Payment.objects.filter(
            bot_user__bot=bot,
            status=Payment.Status.COMPLETED,
            completed_at__date=current_date
        )
        
        payments_count = day_payments.count()
        payments_total = day_payments.aggregate(
            total=Sum('amount')
        )['total'] or Decimal('0')
        
        # Создаём/обновляем запись
        DailyStatistics.objects.update_or_create(
            bot=bot,
            date=current_date,
            defaults={
                'new_users': new_users,
                'total_users': total_users,
                'total_reactions': reactions,
                'total_payments': payments_count,
                'total_revenue': payments_total,
            }
        )
    
    return True
