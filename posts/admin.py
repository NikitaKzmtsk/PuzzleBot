from django.contrib import admin
from .models import Post, Button, Scenario, ScenarioStep, ScenarioDelivery, Reaction

class ButtonInline(admin.TabularInline):
    model = Button
    extra = 1

@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display = ['title', 'bot', 'post_type', 'prevent_forwarding', 'created_at']
    list_filter = ['post_type', 'prevent_forwarding', 'created_at']
    search_fields = ['title', 'content']
    inlines = [ButtonInline]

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