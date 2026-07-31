from django.urls import path
from . import views

urlpatterns = [
    # Главная
    path('', views.index, name='index'),
    
    # Аутентификация
    path('logout/', views.custom_logout, name='logout'),
    
    # Регистрация пользователей (только для админа)
    path('register/', views.register_user, name='register_user'),
    
    # Проекты
    path('create-project/', views.create_project, name='create_project'),
    path('switch-project/<int:project_id>/', views.switch_project, name='switch_project'),
    path('project/<int:project_id>/manage/', views.manage_project, name='manage_project'),
    path('project/<int:project_id>/delete/', views.delete_project, name='delete_project'),  # Новая строка
    path('project/<int:project_id>/add-user/', views.add_user_to_project, name='add_user_to_project'),
    path('project/<int:project_id>/remove-user/<int:user_id>/', views.remove_user_from_project, name='remove_user_from_project'),
    path('project/<int:project_id>/set-admin/<int:user_id>/', views.set_admin_status, name='set_admin_status'),
    
    # Предложения
    path('create/', views.create_offer, name='create_offer'),
    path('offer/<str:offer_id>/', views.offer_detail, name='offer_detail'),
    path('offer/<str:offer_id>/edit/', views.edit_offer, name='edit_offer'),
    path('offer/<str:offer_id>/delete/', views.delete_offer, name='delete_offer'),
    path('offer/<str:offer_id>/vote/', views.vote_offer, name='vote_offer'),
    
    # Комментарии
    path('comment/<int:comment_id>/edit/', views.edit_comment, name='edit_comment'),
    path('comment/<int:comment_id>/delete/', views.delete_comment, name='delete_comment'),
    
    # Фильтр по статусу
    path('status/<str:status>/', views.offers_by_status, name='offers_by_status'),
]