from django.contrib import admin
from django.utils.html import format_html

from .models import NotificationQueue, NotificationLog


@admin.register(NotificationQueue)
class NotificationQueueAdmin(admin.ModelAdmin):
    list_display = [
        'id', 'user', 'notification_type', 'match_short',
        'status_badge', 'scheduled_at', 'days_before', 'retry_count'
    ]
    list_filter = ['status', 'notification_type', 'scheduled_at']
    search_fields = ['user__telegram_id', 'user__username', 'message']
    date_hierarchy = 'scheduled_at'
    readonly_fields = ['created_at', 'updated_at', 'sent_at']

    fieldsets = (
        ('Получатель', {
            'fields': ('user', 'match')
        }),
        ('Уведомление', {
            'fields': ('notification_type', 'message', 'days_before')
        }),
        ('Статус', {
            'fields': ('status', 'scheduled_at', 'sent_at')
        }),
        ('Повторы', {
            'fields': ('retry_count', 'max_retries', 'error_message'),
            'classes': ('collapse',)
        }),
        ('Системные', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )

    actions = ['cancel_notifications', 'retry_failed']

    def match_short(self, obj):
        if obj.match:
            return f"{obj.match.home_team.short_name} vs {obj.match.away_team.short_name}"
        return '-'
    match_short.short_description = 'Матч'

    def status_badge(self, obj):
        colors = {
            'pending': '#ffc107',
            'sending': '#17a2b8',
            'sent': '#28a745',
            'failed': '#dc3545',
            'cancelled': '#6c757d',
        }
        color = colors.get(obj.status, '#6c757d')
        return format_html(
            '<span style="background-color: {}; color: white; padding: 3px 8px; '
            'border-radius: 3px; font-size: 11px;">{}</span>',
            color, obj.get_status_display()
        )
    status_badge.short_description = 'Статус'

    @admin.action(description='Отменить выбранные уведомления')
    def cancel_notifications(self, request, queryset):
        count = queryset.filter(status=NotificationQueue.Status.PENDING).update(
            status=NotificationQueue.Status.CANCELLED
        )
        self.message_user(request, f'Отменено {count} уведомлений')

    @admin.action(description='Повторить неудачные')
    def retry_failed(self, request, queryset):
        count = 0
        for notification in queryset.filter(status=NotificationQueue.Status.FAILED):
            if notification.can_retry:
                notification.status = NotificationQueue.Status.PENDING
                notification.save()
                count += 1
        self.message_user(request, f'Поставлено на повтор {count} уведомлений')


@admin.register(NotificationLog)
class NotificationLogAdmin(admin.ModelAdmin):
    list_display = ['user_telegram_id', 'success', 'message_short', 'created_at']
    list_filter = ['success', 'created_at']
    search_fields = ['user_telegram_id', 'message']
    date_hierarchy = 'created_at'
    readonly_fields = ['notification', 'user_telegram_id', 'message', 'success', 'error_message', 'created_at']

    def message_short(self, obj):
        if len(obj.message) > 50:
            return obj.message[:50] + '...'
        return obj.message
    message_short.short_description = 'Сообщение'

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
