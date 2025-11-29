from django.contrib import admin
from .models import TelegramBot, BotUser, CRMIntegration

@admin.register(TelegramBot)
class TelegramBotAdmin(admin.ModelAdmin):
    list_display = ['name', 'owner', 'is_active', 'created_at']
    list_filter = ['is_active', 'created_at']
    search_fields = ['name', 'token']

@admin.register(BotUser)
class BotUserAdmin(admin.ModelAdmin):
    list_display = ['telegram_id', 'username', 'first_name', 'bot', 'created_at']
    list_filter = ['bot', 'created_at']
    search_fields = ['telegram_id', 'username', 'first_name']


@admin.register(CRMIntegration)
class CRMIntegrationAdmin(admin.ModelAdmin):
    list_display = ['owner', 'name', 'crm_type', 'is_active', 'last_synced_at']
    list_filter = ['crm_type', 'is_active']
    search_fields = ['owner__username', 'name']