from django.contrib import admin
from .models import Post, PostMedia, Button, Scenario, ScenarioStep, ScenarioDelivery, Reaction, Payment

class ButtonInline(admin.TabularInline):
    model = Button
    extra = 1

class PostMediaInline(admin.TabularInline):
    model = PostMedia
    extra = 1
    fields = ['media_type', 'file', 'order']

@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display = ['title', 'bot', 'prevent_forwarding', 'created_at']
    list_filter = ['prevent_forwarding', 'created_at']
    search_fields = ['title', 'content']
    inlines = [PostMediaInline, ButtonInline]

@admin.register(PostMedia)
class PostMediaAdmin(admin.ModelAdmin):
    list_display = ['post', 'media_type', 'order', 'created_at']
    list_filter = ['media_type', 'created_at']
    search_fields = ['post__title']

class ScenarioStepInline(admin.TabularInline):
    model = ScenarioStep
    extra = 1

@admin.register(Scenario)
class ScenarioAdmin(admin.ModelAdmin):
    list_display = ['name', 'bot', 'is_active']
    list_filter = ['is_active']
    search_fields = ['name', 'description']
    inlines = [ScenarioStepInline]

@admin.register(ScenarioStep)
class ScenarioStepAdmin(admin.ModelAdmin):
    list_display = ['scenario', 'post', 'order', 'delay_minutes']
    list_filter = ['scenario']
    search_fields = ['scenario__name', 'post__title']


@admin.register(ScenarioDelivery)
class ScenarioDeliveryAdmin(admin.ModelAdmin):
    list_display = ['scenario', 'bot_user', 'step', 'scheduled_at', 'status', 'sent_at']
    list_filter = ['status', 'scenario']
    search_fields = ['scenario__name', 'bot_user__telegram_id', 'step__post__title']
    readonly_fields = ['created_at', 'updated_at', 'run_id', 'error_message']


@admin.register(Reaction)
class ReactionAdmin(admin.ModelAdmin):
    list_display = ['button', 'bot_user', 'created_at']
    search_fields = ['button__post__title', 'bot_user__telegram_id']


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ['id', 'bot_user', 'amount', 'currency', 'status', 'created_at', 'completed_at']
    list_filter = ['status', 'currency', 'created_at']
    search_fields = ['bot_user__telegram_id', 'telegram_payment_charge_id', 'invoice_payload']
    readonly_fields = ['created_at', 'completed_at', 'telegram_payment_charge_id', 'provider_payment_charge_id']
    
    def get_queryset(self, request):
        qs = super().get_queryset(request)
        return qs.select_related('bot_user', 'bot_user__bot', 'button')