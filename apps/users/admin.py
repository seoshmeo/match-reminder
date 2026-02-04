from django.contrib import admin

from .models import TelegramUser, Subscription


class SubscriptionInline(admin.TabularInline):
    model = Subscription
    extra = 0
    readonly_fields = ['created_at']


@admin.register(TelegramUser)
class TelegramUserAdmin(admin.ModelAdmin):
    list_display = [
        'telegram_id', 'username', 'full_name',
        'is_active', 'is_blocked', 'subscriptions_count', 'created_at'
    ]
    list_filter = ['is_active', 'is_blocked', 'language_code']
    search_fields = ['telegram_id', 'username', 'first_name', 'last_name']
    readonly_fields = ['telegram_id', 'created_at', 'updated_at']
    inlines = [SubscriptionInline]

    fieldsets = (
        ('Telegram', {
            'fields': ('telegram_id', 'username', 'first_name', 'last_name', 'language_code')
        }),
        ('Статус', {
            'fields': ('is_active', 'is_blocked')
        }),
        ('Системные', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )

    def subscriptions_count(self, obj):
        return obj.subscriptions.filter(is_active=True).count()
    subscriptions_count.short_description = 'Подписки'


@admin.register(Subscription)
class SubscriptionAdmin(admin.ModelAdmin):
    list_display = [
        'user', 'team', 'reminder_days_display',
        'notify_on_changes', 'notify_on_cancel', 'is_active', 'created_at'
    ]
    list_filter = ['team', 'is_active', 'notify_on_changes', 'notify_on_cancel']
    search_fields = ['user__telegram_id', 'user__username', 'team__name']
    readonly_fields = ['created_at', 'updated_at']

    def reminder_days_display(self, obj):
        if obj.reminder_days:
            return ', '.join(f"{d}д" for d in sorted(obj.reminder_days))
        return '-'
    reminder_days_display.short_description = 'Напоминания'
