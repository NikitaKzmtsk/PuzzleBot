from django.urls import path
from . import views
from .webhook_handlers import telegram_webhook

urlpatterns = [
    # Управление ботами
    path('create/', views.bot_create, name='bot_create'),
    path('<int:bot_id>/', views.bot_management, name='bot_management'),
    path('<int:bot_id>/users/', views.bot_users_list, name='bot_users_list'),
    path('<int:bot_id>/users/<int:user_id>/delete/', views.bot_user_delete, name='bot_user_delete'),
    
    # Статистика
    path('<int:bot_id>/statistics/', views.bot_statistics, name='bot_statistics'),
    path('<int:bot_id>/statistics/api/', views.bot_statistics_api, name='bot_statistics_api'),
    path('<int:bot_id>/statistics/recalculate/', views.recalculate_stats, name='recalculate_stats'),
    
    # CRM
    path('crm/', views.crm_settings, name='crm_settings'),
    
    # Polling
    path('polling/', views.polling_status, name='polling_status'),
    
    # Автоответчик
    path('<int:bot_id>/ai/', views.bot_ai_settings, name='bot_ai_settings'),
    path('<int:bot_id>/ai/test-llm/', views.test_llm_connection, name='test_llm_connection'),
    path('<int:bot_id>/ai/logs/', views.ai_response_logs, name='ai_response_logs'),
    
    # База знаний
    path('<int:bot_id>/knowledge/', views.knowledge_base_list, name='knowledge_base_list'),
    path('<int:bot_id>/knowledge/create/', views.knowledge_base_create, name='knowledge_base_create'),
    path('<int:bot_id>/knowledge/<int:item_id>/edit/', views.knowledge_base_edit, name='knowledge_base_edit'),
    path('<int:bot_id>/knowledge/<int:item_id>/delete/', views.knowledge_base_delete, name='knowledge_base_delete'),
    path('<int:bot_id>/knowledge/test/', views.knowledge_base_test, name='knowledge_base_test'),
    path('<int:bot_id>/knowledge/export/', views.knowledge_base_export, name='knowledge_base_export'),
    path('<int:bot_id>/knowledge/import/', views.knowledge_base_import, name='knowledge_base_import'),
    
    # Категории базы знаний
    path('<int:bot_id>/knowledge/categories/', views.knowledge_category_list, name='knowledge_category_list'),
    
    # Webhook для Telegram
    path('', telegram_webhook, name='telegram_webhook'),
]
