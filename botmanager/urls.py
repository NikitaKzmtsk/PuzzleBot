from django.urls import path
from . import views
from . import webhook_handlers

urlpatterns = [
    path('create/', views.bot_create, name='bot_create'),
    path('manage/<int:bot_id>/', views.bot_management, name='bot_management'),
    path('crm/', views.crm_settings, name='crm_settings'),
]

# Webhook URL должен быть отдельно, так как у него другой путь
webhook_patterns = [
    path('', webhook_handlers.telegram_webhook, name='telegram_webhook'),
]