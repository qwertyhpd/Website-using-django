from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth import logout, login, authenticate
from django.contrib.auth.models import User
from django.db.models import Count, Q
from django.utils import timezone
from datetime import timedelta
from .models import Offers, Vote, Comment, UserProfile, Project
import uuid
import json

def get_user_current_project(request):
    """Получить текущий проект пользователя"""
    if request.user.is_authenticated:
        profile, created = UserProfile.objects.get_or_create(user=request.user)
        if profile.current_project:
            return profile.current_project
        # Если нет текущего проекта, берем первый доступный
        first_project = Project.objects.filter(users=request.user).first()
        if first_project:
            profile.current_project = first_project
            profile.save()
            return first_project
    return None

def index(request):
    """
    Главная страница со списком предложений
    """
    current_project = get_user_current_project(request)
    
    # Получаем все проекты пользователя
    user_projects = []
    if request.user.is_authenticated:
        user_projects = Project.objects.filter(users=request.user)
    
    # Получаем предложения текущего проекта
    if current_project:
        offers = Offers.objects.filter(project=current_project)
    else:
        offers = Offers.objects.none()
    
    # Сортируем по голосам
    sorted_offers = sorted(offers, key=lambda x: (-x.get_total_votes(), x.date))
    
    # Подсчет статистики по статусам
    total_count = offers.count()
    new_count = offers.filter(status='new').count()
    work_count = offers.filter(status='work').count()
    pleasant_count = offers.filter(status='pleasant_ones').count()
    rejected_count = offers.filter(status='rejected').count()
    
    # Разделяем по статусам и сортируем
    new_offers = sorted(offers.filter(status='new'), key=lambda x: (-x.get_total_votes(), x.date))
    work_offers = sorted(offers.filter(status='work'), key=lambda x: (-x.get_total_votes(), x.date))
    pleasant_offers = sorted(offers.filter(status='pleasant_ones'), key=lambda x: (-x.get_total_votes(), x.date))
    rejected_offers = sorted(offers.filter(status='rejected'), key=lambda x: (-x.get_total_votes(), x.date))
    
    # Количество голосов пользователя
    user_votes_count = 3
    max_votes_per_user = 3
    
    if request.user.is_authenticated:
        profile, created = UserProfile.objects.get_or_create(user=request.user)
        
        if current_project:
            max_votes_per_user = current_project.votes_per_user
            # Проверяем сброс голосов
            if profile.last_vote_reset + timedelta(days=current_project.votes_reset_days) <= timezone.now():
                profile.reset_votes(current_project)
            user_votes_count = profile.available_votes
        else:
            max_votes_per_user = 3
            if profile.last_vote_reset + timedelta(days=14) <= timezone.now():
                profile.reset_votes()
            user_votes_count = profile.available_votes
        
        # Добавляем информацию о голосе пользователя для каждого предложения
        for offer in offers:
            vote = Vote.objects.filter(offer=offer, user=request.user).first()
            offer.user_vote = vote.vote_type if vote else None
    
    context = {
        'offers': offers,
        'total_count': total_count,
        'new_count': new_count,
        'work_count': work_count,
        'pleasant_count': pleasant_count,
        'rejected_count': rejected_count,
        'new_offers': new_offers,
        'work_offers': work_offers,
        'pleasant_offers': pleasant_offers,
        'rejected_offers': rejected_offers,
        'user_votes_count': user_votes_count,
        'max_votes_per_user': max_votes_per_user,
        'current_project': current_project,
        'user_projects': user_projects,
        'is_admin': request.user.is_authenticated and current_project and request.user in current_project.admins.all(),
        'is_superuser': request.user.is_superuser,
    }
    
    return render(request, 'index.html', context)

@login_required
def switch_project(request, project_id):
    """
    Переключение между проектами
    """
    project = get_object_or_404(Project, pk=project_id)
    
    # Проверяем, что пользователь участник проекта
    if request.user not in project.users.all():
        messages.error(request, '❌ У вас нет доступа к этому проекту')
        return redirect('index')
    
    profile, created = UserProfile.objects.get_or_create(user=request.user)
    profile.current_project = project
    # Устанавливаем количество голосов из проекта при переключении
    profile.available_votes = project.votes_per_user
    profile.last_vote_reset = timezone.now()
    profile.save()
    
    messages.success(request, f'✅ Переключено на проект "{project.name}"')
    return redirect('index')

@login_required
def create_project(request):
    """
    Создание нового проекта
    """
    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        description = request.POST.get('description', '').strip()
        votes_per_user = int(request.POST.get('votes_per_user', 3))
        votes_reset_days = int(request.POST.get('votes_reset_days', 14))
        
        if not name:
            messages.error(request, '❌ Название проекта обязательно')
            return render(request, 'create_project.html')
        
        # Создаем проект
        project = Project.objects.create(
            name=name,
            description=description,
            created_by=request.user,
            votes_per_user=votes_per_user,
            votes_reset_days=votes_reset_days
        )
        
        # Добавляем создателя как администратора и пользователя
        project.admins.add(request.user)
        project.users.add(request.user)
        project.save()
        
        # Устанавливаем текущий проект и количество голосов
        profile, created = UserProfile.objects.get_or_create(user=request.user)
        profile.current_project = project
        profile.available_votes = project.votes_per_user
        profile.last_vote_reset = timezone.now()
        profile.save()
        
        messages.success(request, f'✅ Проект "{name}" создан!')
        return redirect('index')
    
    return render(request, 'create_project.html')

@login_required
def register_user(request):
    """
    Регистрация нового пользователя (только для администраторов и суперпользователей)
    """
    # Проверяем права
    if not request.user.is_superuser:
        messages.error(request, '❌ Только администратор может регистрировать пользователей')
        return redirect('index')
    
    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '').strip()
        password2 = request.POST.get('password2', '').strip()
        first_name = request.POST.get('first_name', '').strip()
        last_name = request.POST.get('last_name', '').strip()
        email = request.POST.get('email', '').strip()
        
        # Валидация
        if not username or not password:
            messages.error(request, '❌ Имя пользователя и пароль обязательны')
            return render(request, 'register_user.html')
        
        if password != password2:
            messages.error(request, '❌ Пароли не совпадают')
            return render(request, 'register_user.html')
        
        if len(password) < 6:
            messages.error(request, '❌ Пароль должен быть не менее 6 символов')
            return render(request, 'register_user.html')
        
        if User.objects.filter(username=username).exists():
            messages.error(request, '❌ Пользователь с таким именем уже существует')
            return render(request, 'register_user.html')
        
        # Создаем пользователя
        user = User.objects.create_user(
            username=username,
            password=password,
            first_name=first_name,
            last_name=last_name,
            email=email
        )
        
        # Создаем профиль
        UserProfile.objects.create(user=user)
        
        messages.success(request, f'✅ Пользователь "{username}" успешно зарегистрирован!')
        return redirect('index')
    
    return render(request, 'register_user.html')

@login_required
def create_offer(request):
    """
    Создание нового предложения
    """
    current_project = get_user_current_project(request)
    
    if not current_project:
        messages.error(request, '❌ Сначала выберите проект')
        return redirect('index')
    
    if request.method == 'POST':
        offer_text = request.POST.get('offer_text', '').strip()
        
        if not offer_text:
            messages.error(request, '❌ Текст предложения не может быть пустым')
            return redirect('index')
        
        if len(offer_text) > 300:
            messages.error(request, '❌ Текст не должен превышать 300 символов')
            return redirect('index')
        
        # Генерируем ID
        offer_id = str(uuid.uuid4())[:8]
        
        # Создаем предложение
        offer = Offers.objects.create(
            offer_id=offer_id,
            offer_text=offer_text,
            name=request.user.get_full_name() or request.user.username,
            author=request.user,
            project=current_project,
            date=timezone.now().strftime("%d.%m.%Y %H:%M"),
            like='0',
            dislike='0',
            status='new'
        )
        
        messages.success(request, '✅ Предложение успешно создано!')
        return redirect('offer_detail', offer_id=offer.offer_id)
    
    return render(request, 'create_offer.html')

def offer_detail(request, offer_id):
    """
    Детальный просмотр предложения
    """
    offer = get_object_or_404(Offers, pk=offer_id)
    comments = Comment.objects.filter(offer=offer)
    
    # Проверяем доступ к проекту
    if request.user.is_authenticated and offer.project:
        if request.user not in offer.project.users.all() and not request.user.is_superuser:
            messages.error(request, '❌ У вас нет доступа к этому предложению')
            return redirect('index')
    
    # Получаем голос пользователя
    user_vote = None
    user_votes_count = 3
    max_votes_per_user = 3
    
    if request.user.is_authenticated:
        user_vote = Vote.objects.filter(offer=offer, user=request.user).first()
        profile, created = UserProfile.objects.get_or_create(user=request.user)
        
        if offer.project:
            max_votes_per_user = offer.project.votes_per_user
            if profile.last_vote_reset + timedelta(days=offer.project.votes_reset_days) <= timezone.now():
                profile.reset_votes(offer.project)
            user_votes_count = profile.available_votes
        else:
            max_votes_per_user = 3
            if profile.last_vote_reset + timedelta(days=14) <= timezone.now():
                profile.reset_votes()
            user_votes_count = profile.available_votes
    
    # Получаем детали голосования
    votes_details = []
    for vote in offer.votes.select_related('user').all():
        votes_details.append({
            'user_name': vote.user.get_full_name() or vote.user.username,
            'vote_type': 'За' if vote.vote_type == 'like' else 'Против',
            'created_at': vote.created_at,
        })
    
    # Обработка комментариев
    if request.method == 'POST' and request.user.is_authenticated:
        comment_text = request.POST.get('comment_text', '').strip()
        if comment_text:
            Comment.objects.create(
                offer=offer,
                user=request.user,
                text=comment_text
            )
            messages.success(request, '💬 Комментарий добавлен!')
            return redirect('offer_detail', offer_id=offer_id)
        else:
            messages.error(request, '❌ Текст комментария не может быть пустым')
    
    context = {
        'offer': offer,
        'comments': comments,
        'user_vote': user_vote,
        'user_votes_count': user_votes_count,
        'max_votes_per_user': max_votes_per_user,
        'votes_details': votes_details,
        'total_votes': offer.get_total_votes(),
        'is_admin': request.user.is_authenticated and offer.project and request.user in offer.project.admins.all(),
        'is_superuser': request.user.is_superuser,
        'is_author': request.user.is_authenticated and offer.author == request.user,
    }
    
    return render(request, 'offer_detail.html', context)

@login_required
def edit_offer(request, offer_id):
    """
    Редактирование предложения
    """
    offer = get_object_or_404(Offers, pk=offer_id)
    
    # Проверяем права
    if offer.author != request.user and not request.user.is_superuser:
        messages.error(request, '❌ Вы не можете редактировать это предложение')
        return redirect('offer_detail', offer_id=offer_id)
    
    if request.method == 'POST':
        offer_text = request.POST.get('offer_text', '').strip()
        
        if not offer_text:
            messages.error(request, '❌ Текст предложения не может быть пустым')
            return render(request, 'edit_offer.html', {'offer': offer})
        
        if len(offer_text) > 300:
            messages.error(request, '❌ Текст не должен превышать 300 символов')
            return render(request, 'edit_offer.html', {'offer': offer})
        
        offer.offer_text = offer_text
        offer.save()
        messages.success(request, '✅ Предложение обновлено!')
        return redirect('offer_detail', offer_id=offer_id)
    
    return render(request, 'edit_offer.html', {'offer': offer})

@login_required
def delete_offer(request, offer_id):
    """
    Удаление предложения
    """
    offer = get_object_or_404(Offers, pk=offer_id)
    
    # Проверяем права
    if offer.author != request.user and not request.user.is_superuser:
        messages.error(request, '❌ У вас нет прав для удаления этого предложения')
        return redirect('offer_detail', offer_id=offer_id)
    
    if request.method == 'POST':
        offer.delete()
        messages.success(request, '🗑️ Предложение удалено!')
        return redirect('index')
    
    return render(request, 'delete_offer.html', {'offer': offer})

@login_required
def vote_offer(request, offer_id):
    """
    Голосование за предложение
    """
    if request.method != 'POST':
        return JsonResponse({'status': 'error', 'message': 'Метод не разрешен'}, status=405)
    
    offer = get_object_or_404(Offers, pk=offer_id)
    
    try:
        data = json.loads(request.body)
        vote_type = data.get('vote_type')
    except:
        vote_type = request.POST.get('vote_type')
    
    if vote_type not in ['like', 'dislike']:
        return JsonResponse({'status': 'error', 'message': 'Неверный тип голоса'}, status=400)
    
    profile, created = UserProfile.objects.get_or_create(user=request.user)
    
    if offer.project:
        reset_days = offer.project.votes_reset_days
        max_votes = offer.project.votes_per_user
    else:
        reset_days = 14
        max_votes = 3
    
    # Проверяем сброс голосов
    if profile.last_vote_reset + timedelta(days=reset_days) <= timezone.now():
        profile.reset_votes(offer.project)
    
    existing_vote = Vote.objects.filter(offer=offer, user=request.user).first()
    
    if existing_vote:
        if existing_vote.vote_type == vote_type:
            # ===== ОТМЕНЯЕМ ГОЛОС =====
            existing_vote.delete()
            profile.available_votes += 1
            profile.save()
            
            like_count = offer.votes.filter(vote_type='like').count()
            dislike_count = offer.votes.filter(vote_type='dislike').count()
            offer.like = str(like_count)
            offer.dislike = str(dislike_count)
            offer.save()
            
            return JsonResponse({
                'status': 'success',
                'message': 'Голос отменен',
                'like': like_count,
                'dislike': dislike_count,
                'total': like_count + dislike_count,
                'user_vote': None,
                'available_votes': profile.available_votes,
                'max_votes': max_votes
            })
        else:
            # ===== МЕНЯЕМ ГОЛОС =====
            existing_vote.vote_type = vote_type
            existing_vote.save()
            
            like_count = offer.votes.filter(vote_type='like').count()
            dislike_count = offer.votes.filter(vote_type='dislike').count()
            offer.like = str(like_count)
            offer.dislike = str(dislike_count)
            offer.save()
            
            return JsonResponse({
                'status': 'success',
                'message': 'Голос изменен',
                'like': like_count,
                'dislike': dislike_count,
                'total': like_count + dislike_count,
                'user_vote': vote_type,
                'available_votes': profile.available_votes,
                'max_votes': max_votes
            })
    else:
        # ===== НОВЫЙ ГОЛОС =====
        if profile.available_votes <= 0:
            return JsonResponse({
                'status': 'error',
                'message': 'У вас нет доступных голосов',
                'available_votes': 0,
                'max_votes': max_votes
            }, status=400)
        
        Vote.objects.create(
            offer=offer,
            user=request.user,
            vote_type=vote_type
        )
        profile.available_votes -= 1
        profile.save()
        
        like_count = offer.votes.filter(vote_type='like').count()
        dislike_count = offer.votes.filter(vote_type='dislike').count()
        offer.like = str(like_count)
        offer.dislike = str(dislike_count)
        offer.save()
        
        return JsonResponse({
            'status': 'success',
            'message': 'Голос учтен!',
            'like': like_count,
            'dislike': dislike_count,
            'total': like_count + dislike_count,
            'user_vote': vote_type,
            'available_votes': profile.available_votes,
            'max_votes': max_votes
        })

@login_required
def edit_comment(request, comment_id):
    """
    Редактирование комментария
    """
    comment = get_object_or_404(Comment, pk=comment_id)
    
    if comment.user != request.user:
        messages.error(request, '❌ Вы не можете редактировать этот комментарий')
        return redirect('offer_detail', offer_id=comment.offer.offer_id)
    
    if request.method == 'POST':
        comment_text = request.POST.get('comment_text', '').strip()
        if comment_text:
            comment.text = comment_text
            comment.save()
            messages.success(request, '✅ Комментарий обновлен')
        else:
            messages.error(request, '❌ Текст комментария не может быть пустым')
        return redirect('offer_detail', offer_id=comment.offer.offer_id)
    
    return render(request, 'edit_comment.html', {'comment': comment})

@login_required
def delete_comment(request, comment_id):
    """
    Удаление комментария
    """
    comment = get_object_or_404(Comment, pk=comment_id)
    
    if comment.user != request.user:
        messages.error(request, '❌ Вы не можете удалить этот комментарий')
        return redirect('offer_detail', offer_id=comment.offer.offer_id)
    
    if request.method == 'POST':
        offer_id = comment.offer.offer_id
        comment.delete()
        messages.success(request, '🗑️ Комментарий удален')
        return redirect('offer_detail', offer_id=offer_id)
    
    return render(request, 'delete_comment.html', {'comment': comment})

@login_required
def manage_project(request, project_id):
    """
    Управление проектом (только для администраторов)
    """
    project = get_object_or_404(Project, pk=project_id)
    
    # Проверяем права
    if request.user not in project.admins.all() and not request.user.is_superuser:
        messages.error(request, '❌ У вас нет прав для управления этим проектом')
        return redirect('index')
    
    if request.method == 'POST':
        # Обновляем настройки проекта
        project.name = request.POST.get('name', project.name)
        project.description = request.POST.get('description', project.description)
        project.votes_per_user = int(request.POST.get('votes_per_user', project.votes_per_user))
        project.votes_reset_days = int(request.POST.get('votes_reset_days', project.votes_reset_days))
        project.meeting_schedule = request.POST.get('meeting_schedule', project.meeting_schedule)
        project.save()
        
        # Обновляем количество голосов у всех участников проекта
        for user in project.users.all():
            profile, created = UserProfile.objects.get_or_create(user=user)
            if profile.current_project == project:
                profile.available_votes = project.votes_per_user
                profile.last_vote_reset = timezone.now()
                profile.save()
        
        messages.success(request, '✅ Настройки проекта обновлены!')
        return redirect('manage_project', project_id=project_id)
    
    # Получаем всех пользователей проекта
    project_users = project.users.all()
    admins = project.admins.all()
    
    context = {
        'project': project,
        'project_users': project_users,
        'admins': admins,
        'is_superuser': request.user.is_superuser,
    }
    
    return render(request, 'manage_project.html', context)

@login_required
def add_user_to_project(request, project_id):
    """
    Добавление пользователя в проект (только для администраторов)
    """
    project = get_object_or_404(Project, pk=project_id)
    
    if request.user not in project.admins.all() and not request.user.is_superuser:
        return JsonResponse({'error': 'Нет прав'}, status=403)
    
    if request.method == 'POST':
        username = request.POST.get('username')
        try:
            user = User.objects.get(username=username)
            
            if user in project.users.all():
                return JsonResponse({'error': 'Пользователь уже в проекте'}, status=400)
            
            project.users.add(user)
            
            # Устанавливаем количество голосов для нового пользователя
            profile, created = UserProfile.objects.get_or_create(user=user)
            if profile.current_project == project or not profile.current_project:
                profile.current_project = project
                profile.available_votes = project.votes_per_user
                profile.last_vote_reset = timezone.now()
                profile.save()
            
            return JsonResponse({'success': True, 'message': f'Пользователь {username} добавлен'})
        except User.DoesNotExist:
            return JsonResponse({'error': 'Пользователь не найден'}, status=404)
    
    return JsonResponse({'error': 'Метод не разрешен'}, status=405)

@login_required
def remove_user_from_project(request, project_id, user_id):
    """
    Удаление пользователя из проекта (только для администраторов)
    """
    project = get_object_or_404(Project, pk=project_id)
    
    if request.user not in project.admins.all() and not request.user.is_superuser:
        return JsonResponse({'error': 'Нет прав'}, status=403)
    
    user = get_object_or_404(User, pk=user_id)
    
    if user == project.created_by:
        return JsonResponse({'error': 'Нельзя удалить создателя проекта'}, status=400)
    
    project.users.remove(user)
    if user in project.admins.all():
        project.admins.remove(user)
    
    return JsonResponse({'success': True, 'message': f'Пользователь {user.username} удален из проекта'})

@login_required
def set_admin_status(request, project_id, user_id):
    """
    Назначение/снятие администратора (только для создателя)
    """
    project = get_object_or_404(Project, pk=project_id)
    
    # Только создатель может назначать администраторов
    if request.user != project.created_by and not request.user.is_superuser:
        return JsonResponse({'error': 'Только создатель проекта может назначать администраторов'}, status=403)
    
    user = get_object_or_404(User, pk=user_id)
    
    if request.method == 'POST':
        is_admin = request.POST.get('is_admin') == 'true'
        
        if is_admin:
            project.admins.add(user)
            project.users.add(user)
            return JsonResponse({'success': True, 'message': f'Пользователь {user.username} назначен администратором'})
        else:
            if user == project.created_by:
                return JsonResponse({'error': 'Нельзя снять права с создателя проекта'}, status=400)
            project.admins.remove(user)
            return JsonResponse({'success': True, 'message': f'Пользователь {user.username} лишен прав администратора'})
    
    return JsonResponse({'error': 'Метод не разрешен'}, status=405)

def offers_by_status(request, status):
    """
    Фильтрация по статусу
    """
    valid_statuses = ['new', 'work', 'pleasant_ones', 'rejected']
    if status not in valid_statuses:
        from django.http import Http404
        raise Http404("Статус не найден")
    
    current_project = get_user_current_project(request)
    
    if current_project:
        offers = Offers.objects.filter(project=current_project, status=status)
    else:
        offers = Offers.objects.filter(status=status)
    
    sorted_offers = sorted(offers, key=lambda x: (-x.get_total_votes(), x.date))
    status_display = dict(Offers.STATUS_CHOICES).get(status, status)
    
    context = {
        'offers': sorted_offers,
        'status': status,
        'status_display': status_display,
        'total_count': offers.count(),
    }
    
    return render(request, 'offers_by_status.html', context)

def custom_logout(request):
    """
    Выход из системы с перенаправлением на главную
    """
    logout(request)
    return redirect('index')

@login_required
def delete_project(request, project_id):
    """
    Удаление проекта (только для создателя или суперпользователя)
    """
    project = get_object_or_404(Project, pk=project_id)
    
    # Проверяем права (только создатель или суперпользователь)
    if request.user != project.created_by and not request.user.is_superuser:
        messages.error(request, '❌ Только создатель проекта может удалить его')
        return redirect('manage_project', project_id=project_id)
    
    if request.method == 'POST':
        project_name = project.name
        # Удаляем проект (все предложения и голоса удалятся каскадно)
        project.delete()
        messages.success(request, f'✅ Проект "{project_name}" успешно удален!')
        
        # Перенаправляем на главную
        return redirect('index')
    
    return render(request, 'delete_project.html', {'project': project})