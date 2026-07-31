from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
import uuid

class Project(models.Model):
    """
    Модель проекта
    """
    name = models.CharField(max_length=255, verbose_name="Название проекта")
    description = models.TextField(blank=True, verbose_name="Описание")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата создания")
    created_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='created_projects', verbose_name="Создатель")
    admins = models.ManyToManyField(User, related_name='admin_projects', verbose_name="Администраторы")
    users = models.ManyToManyField(User, related_name='projects', verbose_name="Пользователи")
    votes_per_user = models.IntegerField(default=3, verbose_name="Голосов на пользователя")
    votes_reset_days = models.IntegerField(default=14, verbose_name="Период сброса голосов (дни)")
    meeting_schedule = models.TextField(blank=True, verbose_name="Расписание встреч")
    is_active = models.BooleanField(default=True, verbose_name="Активен")
    
    def __str__(self):
        return self.name
    
    class Meta:
        verbose_name = "Проект"
        verbose_name_plural = "Проекты"


class Offers(models.Model):
    # Статус предложения
    STATUS_CHOICES = [
        ('new', 'Новое'),
        ('work', 'В работе'),
        ('pleasant_ones', 'Принятые'),
        ('rejected', 'Отклонённые'),
    ]
    
    offer_id = models.CharField(
        max_length=50,
        primary_key=True,
        verbose_name="Номер предложения"
    )
    offer_text = models.CharField(max_length=300, verbose_name="Текст предложения")
    name = models.CharField(max_length=255, verbose_name='ФИО')
    author = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True, verbose_name="Автор")
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='offers', null=True, blank=True, verbose_name="Проект")
    date = models.CharField(max_length=30, verbose_name="Дата добавления")
    like = models.CharField(max_length=255, verbose_name="Лайки", default='0')
    dislike = models.CharField(max_length=255, verbose_name="Дизлайк", default='0')
    status = models.CharField(
        max_length=30, 
        choices=STATUS_CHOICES, 
        default='new', 
        verbose_name="Статус"
    )
    
    def __str__(self):
        return f"{self.name} ({self.offer_id}): {self.offer_text}"
    
    def get_total_votes(self):
        return int(self.like or 0) + int(self.dislike or 0)
    
    class Meta:
        verbose_name = "Предложение"
        verbose_name_plural = "Предложения"
        ordering = ['-date']


class Vote(models.Model):
    VOTE_TYPES = [
        ('like', 'Лайк'),
        ('dislike', 'Дизлайк'),
    ]
    
    offer = models.ForeignKey(Offers, on_delete=models.CASCADE, related_name='votes')
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    vote_type = models.CharField(max_length=10, choices=VOTE_TYPES)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        unique_together = ['offer', 'user']


class Comment(models.Model):
    offer = models.ForeignKey(Offers, on_delete=models.CASCADE, related_name='comments')
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    text = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['created_at']


class UserProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    available_votes = models.IntegerField(default=3)
    last_vote_reset = models.DateTimeField(auto_now_add=True)
    current_project = models.ForeignKey(Project, on_delete=models.SET_NULL, null=True, blank=True, related_name='active_users', verbose_name="Текущий проект")
    
    def reset_votes(self, project=None):
        """Сброс голосов до значения из проекта или по умолчанию"""
        if project:
            self.available_votes = project.votes_per_user
        else:
            self.available_votes = 3
        self.last_vote_reset = timezone.now()
        self.save()