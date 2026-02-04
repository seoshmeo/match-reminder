from django.contrib import admin
from django.utils.html import format_html

from .models import Team, Match, MatchChangeHistory


@admin.register(Team)
class TeamAdmin(admin.ModelAdmin):
    list_display = ['name', 'short_name', 'football_data_id', 'created_at']
    search_fields = ['name', 'name_en', 'short_name']
    readonly_fields = ['created_at', 'updated_at']


class MatchChangeHistoryInline(admin.TabularInline):
    model = MatchChangeHistory
    extra = 0
    readonly_fields = ['change_type', 'old_value', 'new_value', 'description', 'created_at']
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Match)
class MatchAdmin(admin.ModelAdmin):
    list_display = [
        'match_display', 'match_date', 'competition',
        'status_badge', 'has_changes', 'source', 'updated_at'
    ]
    list_filter = ['status', 'has_changes', 'source', 'home_team', 'away_team']
    search_fields = ['home_team__name', 'away_team__name', 'competition', 'venue']
    date_hierarchy = 'match_date'
    readonly_fields = ['created_at', 'updated_at']
    inlines = [MatchChangeHistoryInline]

    fieldsets = (
        ('Команды', {
            'fields': ('home_team', 'away_team')
        }),
        ('Время и место', {
            'fields': ('match_date', 'competition', 'venue')
        }),
        ('Статус', {
            'fields': ('status', 'has_changes')
        }),
        ('Результат', {
            'fields': ('home_score', 'away_score'),
            'classes': ('collapse',)
        }),
        ('Внешние данные', {
            'fields': ('football_data_id', 'external_id', 'source'),
            'classes': ('collapse',)
        }),
        ('Системные', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )

    def match_display(self, obj):
        return f"{obj.home_team.short_name} vs {obj.away_team.short_name}"
    match_display.short_description = 'Матч'

    def status_badge(self, obj):
        colors = {
            'scheduled': '#28a745',
            'postponed': '#ffc107',
            'cancelled': '#dc3545',
            'in_play': '#17a2b8',
            'finished': '#6c757d',
        }
        color = colors.get(obj.status, '#6c757d')
        return format_html(
            '<span style="background-color: {}; color: white; padding: 3px 8px; '
            'border-radius: 3px; font-size: 11px;">{}</span>',
            color, obj.get_status_display()
        )
    status_badge.short_description = 'Статус'


@admin.register(MatchChangeHistory)
class MatchChangeHistoryAdmin(admin.ModelAdmin):
    list_display = ['match', 'change_type', 'notifications_sent', 'created_at']
    list_filter = ['change_type', 'notifications_sent']
    search_fields = ['match__home_team__name', 'match__away_team__name']
    readonly_fields = ['match', 'change_type', 'old_value', 'new_value', 'description', 'created_at']
    date_hierarchy = 'created_at'
