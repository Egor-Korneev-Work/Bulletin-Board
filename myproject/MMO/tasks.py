
from celery import shared_task
from django.core.mail import send_mail
from django.utils import timezone
from django.conf import settings
from django.template.loader import render_to_string
from .models import Post, CustomUser
from datetime import timedelta

@shared_task
def send_weekly_newsletter():
    """
    Отправляет еженедельный email-рассылку всем пользователям
    с новыми объявлениями за прошлую неделю (с понедельника по воскресенье)
    """
    # Рассчитываем диапазон: прошлая неделя (понедельник - воскресенье)
    today = timezone.now().date()
    last_monday = today - timedelta(days=today.weekday() + 7)  # прошлый понедельник
    last_sunday = last_monday + timedelta(days=6)  # прошлое воскресенье

    # Найдем все объявления, созданные за прошлую неделю
    new_posts = Post.objects.filter(
        created_at__date__gte=last_monday,
        created_at__date__lte=last_sunday
    ).order_by('-created_at')

    if not new_posts.exists():
        print("Нет новых объявлений за прошлую неделю.")
        return

    # Получаем всех пользователей (или только активных)
    users = CustomUser.objects.filter(is_active=True)

    # Формируем HTML-шаблон письма
    subject = 'Новые объявления за прошлую неделю — только для вас!'

    for user in users:
        # Формируем контекст для шаблона
        context = {
            'user': user,
            'posts': new_posts,
            'week_start': last_monday.strftime('%d %B %Y'),
            'week_end': last_sunday.strftime('%d %B %Y'),
            'post_count': new_posts.count(),
        }

        # Генерируем HTML-письмо
        html_message = render_to_string('email/weekly_newsletter.html', context)
        plain_message = f'''
Здравствуйте, {user.username}!

Вот новые объявления, опубликованные с {last_monday.strftime('%d %B %Y')} по {last_sunday.strftime('%d %B %Y')}:

{chr(10).join([f"- {post.title} (https://ваш-сайт.рф/post/{post.id}/)" for post in new_posts])}

Всего новых объявлений: {new_posts.count()}.

С уважением,
Команда Объявлений
        '''

        try:
            send_mail(
                subject=subject,
                message=plain_message,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[user.email],
                html_message=html_message,
                fail_silently=False,
            )
            print(f"Письмо отправлено {user.email}")
        except Exception as e:
            print(f"Ошибка отправки письма {user.email}: {e}")