from django.contrib import admin
from django.utils.html import format_html
from .models import (
    TelegramBot, BotUser, CRMIntegration, 
    KnowledgeBase, KnowledgeBaseCategory, 
    BotSettings, AIDialogSession, AIResponseLog
)


@admin.register(TelegramBot)
class TelegramBotAdmin(admin.ModelAdmin):
    list_display = ['name', 'owner', 'is_active', 'created_at', 'users_count']
    list_filter = ['is_active', 'created_at']
    search_fields = ['name', 'token', 'owner__username']
    readonly_fields = ['created_at']
    
    def users_count(self, obj):
        return obj.botuser_set.count()
    users_count.short_description = 'Пользователей'


@admin.register(BotUser)
class BotUserAdmin(admin.ModelAdmin):
    list_display = ['telegram_id', 'username', 'first_name', 'bot', 'created_at', 'last_activity']
    list_filter = ['bot', 'created_at']
    search_fields = ['telegram_id', 'username', 'first_name']
    readonly_fields = ['created_at', 'last_activity']


@admin.register(CRMIntegration)
class CRMIntegrationAdmin(admin.ModelAdmin):
    list_display = ['owner', 'name', 'crm_type', 'is_active', 'last_synced_at']
    list_filter = ['crm_type', 'is_active']
    search_fields = ['owner__username', 'name']


class KnowledgeBaseInline(admin.TabularInline):
    model = KnowledgeBase
    extra = 0
    fields = ['question', 'is_active', 'priority', 'use_count']
    readonly_fields = ['use_count']


@admin.register(KnowledgeBaseCategory)
class KnowledgeBaseCategoryAdmin(admin.ModelAdmin):
    list_display = ['name', 'bot', 'order', 'items_count']
    list_filter = ['bot']
    search_fields = ['name']
    ordering = ['bot', 'order', 'name']
    inlines = [KnowledgeBaseInline]
    
    def items_count(self, obj):
        return obj.items.count()
    items_count.short_description = 'Записей'


@admin.register(KnowledgeBase)
class KnowledgeBaseAdmin(admin.ModelAdmin):
    list_display = ['question', 'bot', 'category', 'is_active', 'priority', 'use_count', 'ab_test_status']
    list_filter = ['bot', 'category', 'is_active', 'exact_match', 'ab_test_enabled']
    search_fields = ['question', 'keywords', 'tags', 'answer']
    readonly_fields = ['use_count', 'variant_a_count', 'variant_b_count', 'created_at', 'updated_at']
    ordering = ['-priority', 'question']
    
    fieldsets = (
        ('Основное', {
            'fields': ('bot', 'category', 'question', 'keywords', 'tags')
        }),
        ('Ответы', {
            'fields': ('answer', 'answer_variant_b', 'ab_test_enabled')
        }),
        ('Настройки', {
            'fields': ('priority', 'is_active', 'exact_match')
        }),
        ('Статистика', {
            'fields': ('use_count', 'variant_a_count', 'variant_b_count', 'created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def ab_test_status(self, obj):
        if obj.ab_test_enabled:
            return format_html(
                '<span style="color: green;">A: {} / B: {}</span>',
                obj.variant_a_count, obj.variant_b_count
            )
        return '-'
    ab_test_status.short_description = 'A/B тест'


@admin.register(BotSettings)
class BotSettingsAdmin(admin.ModelAdmin):
    list_display = ['bot', 'auto_reply_enabled', 'response_mode', 'llm_enabled', 'llm_provider']
    list_filter = ['auto_reply_enabled', 'response_mode', 'llm_enabled', 'llm_provider']
    search_fields = ['bot__name']
    
    fieldsets = (
        ('Основные настройки', {
            'fields': (
                'bot', 'auto_reply_enabled', 'response_mode',
                'default_reply'
            )
        }),
        ('Контекст', {
            'fields': ('context_enabled', 'max_history_messages', 'knowledge_confidence_threshold')
        }),
        ('LLM настройки', {
            'fields': (
                'llm_enabled', 'llm_provider', 'llm_model',
                'llm_base_url', 'llm_folder_id', 'llm_system_prompt',
                'llm_max_tokens', 'llm_temperature', 'fallback_to_llm'
            ),
            'classes': ('collapse',)
        }),
    )


@admin.register(AIDialogSession)
class AIDialogSessionAdmin(admin.ModelAdmin):
    list_display = ['bot_user', 'created_at', 'updated_at', 'history_count']
    readonly_fields = ['created_at', 'updated_at', 'history']
    
    def history_count(self, obj):
        return len(obj.history) if obj.history else 0
    history_count.short_description = 'Сообщений в истории'


@admin.register(AIResponseLog)
class AIResponseLogAdmin(admin.ModelAdmin):
    list_display = ['created_at', 'bot', 'bot_user', 'response_source', 'confidence_score']
    list_filter = ['bot', 'response_source', 'created_at']
    search_fields = ['user_message', 'bot_response']
    readonly_fields = ['created_at', 'bot', 'bot_user', 'user_message', 'bot_response', 
                        'response_source', 'matched_knowledge', 'confidence_score',
                        'llm_model_used', 'tokens_used']
    ordering = ['-created_at']
    
    def has_add_permission(self, request):
        return False
    
    def has_change_permission(self, request, obj=None):
        return False
