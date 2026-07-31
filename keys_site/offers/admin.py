from django.contrib import admin
from .models import Offers, Vote, Comment, UserProfile, Project

# ===== Регистрация модели Project =====
@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'created_by', 'votes_per_user', 'votes_reset_days', 'users_count', 'created_at')
    list_filter = ('created_at', 'is_active')
    search_fields = ('name', 'description', 'created_by__username')
    readonly_fields = ('created_at',)
    filter_horizontal = ('admins', 'users')
    
    def users_count(self, obj):
        return obj.users.count()
    users_count.short_description = 'Участников'
    
    fieldsets = (
        ('Основная информация', {
            'fields': ('name', 'description', 'created_by', 'created_at')
        }),
        ('Настройки голосования', {
            'fields': ('votes_per_user', 'votes_reset_days')
        }),
        ('Участники и администраторы', {
            'fields': ('users', 'admins')
        }),
        ('Дополнительно', {
            'fields': ('meeting_schedule', 'is_active')
        }),
    )


@admin.register(Offers)
class OffersAdmin(admin.ModelAdmin):
    list_display = ['offer_id', 'name', 'offer_text', 'project', 'status', 'get_total_votes', 'date']
    list_filter = ['status', 'date', 'project']
    search_fields = ['offer_text', 'name', 'offer_id']
    readonly_fields = ['offer_id', 'date']
    
    def get_total_votes(self, obj):
        return obj.get_total_votes()
    get_total_votes.short_description = 'Всего голосов'


@admin.register(Vote)
class VoteAdmin(admin.ModelAdmin):
    list_display = ['offer', 'user', 'vote_type', 'created_at']
    list_filter = ['vote_type', 'created_at']
    search_fields = ['offer__offer_id', 'user__username']


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ['offer', 'user', 'text_preview', 'created_at']
    list_filter = ['created_at']
    search_fields = ['offer__offer_id', 'user__username', 'text']
    
    def text_preview(self, obj):
        return obj.text[:50] + '...' if len(obj.text) > 50 else obj.text
    text_preview.short_description = 'Текст комментария'


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ['user', 'available_votes', 'current_project', 'last_vote_reset']
    list_filter = ['current_project']
    search_fields = ['user__username', 'user__email']