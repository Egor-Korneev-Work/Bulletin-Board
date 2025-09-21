from django.shortcuts import render, get_object_or_404
from django.views.generic import ListView, DetailView, CreateView, UpdateView
from .models import Post, Response
from .forms import PostForm, ResponseForm
from django.shortcuts import render, redirect
from django.contrib import messages
from django.core.mail import send_mail
from django.conf import settings
from django.contrib.auth import login
from django.urls import reverse_lazy
from django.utils import timezone
from .models import CustomUser, UserActivation
from .forms import RegisterForm
import random
from django.core.mail import EmailMessage
import logging
from django.utils.encoding import force_str
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin

class PostsList(ListView):
    model = Post
    template_name = 'post/post.html'
    context_object_name = 'posts'
    paginate_by = 10

class MyPostsView(LoginRequiredMixin, ListView):
    model = Post
    template_name = 'post/my_post.html'
    context_object_name = 'posts'
    paginate_by = 5

    def get_queryset(self):
        # Только объявления текущего пользователя
        return Post.objects.filter(author=self.request.user).order_by('-created_at')

class PostDetail(DetailView):
    model = Post
    template_name = 'post/posts.html'
    context_object_name = 'posts'

class PostCreate(LoginRequiredMixin, CreateView):
    form_class = PostForm
    model = Post
    template_name = 'post/post_create.html'
    success_url = reverse_lazy('my_posts')

    def form_valid(self, form):
        form.instance.author = self.request.user  # 👈 Присваиваем автора
        return super().form_valid(form)

class PostUpdate(LoginRequiredMixin, UserPassesTestMixin, UpdateView):
    model = Post
    fields = ['title', 'content', 'category']  # 👈 те же поля, что и при создании
    template_name = 'post/post_update.html'  # 👈 новый шаблон
    success_url = reverse_lazy('my_posts')  # 👈 после редактирования — на мои объявления

    def test_func(self):
        """Проверка: пользователь — автор объявления?"""
        post = self.get_object()
        return self.request.user == post.author

def profile(request):
    return render(request, 'profile.html')

class CreateResponseView(LoginRequiredMixin, CreateView):
    model = Response
    form_class = ResponseForm
    template_name = 'post/create_response.html'

    def form_valid(self, form):
        # Получаем пост по ID из URL
        post = self.get_post()
        form.instance.post = post
        form.instance.author = self.request.user

        # Сохраняем отклик
        response = form.save()

        # ✅ ОТПРАВКА EMAIL АВТОРУ ОБЪЯВЛЕНИЯ
        author = post.author
        author_email = author.email
        responder_name = self.request.user.username
        post_title = post.title
        response_text = response.text

        subject = force_str(f'Новый отклик на ваше объявление "{post_title}"')
        message = force_str(f'''
Здравствуйте, {author.username}!

На ваше объявление "{post_title}" поступил новый отклик от пользователя {responder_name}.

Текст отклика:
{response_text}

Перейти к объявлению: https://ваш-сайт.рф/post/{post.id}/

С уважением,
Команда Объявлений
        ''')

        from_email = settings.DEFAULT_FROM_EMAIL

        try:
            email = EmailMessage(
                subject=subject,
                body=message,
                from_email=from_email,
                to=[author_email],
            )
            email.encoding = 'utf-8'  # 👈 ГАРАНТИРУЕТ КИРИЛЛИЦУ
            email.send(fail_silently=False)
            messages.success(self.request, 'Ваш отклик отправлен! Автор объявления получил уведомление.')
        except Exception as e:
            messages.warning(self.request, 'Ваш отклик отправлен, но уведомление автору не удалось доставить. Попробуйте позже.')
            import logging
            logging.error(f"Ошибка отправки уведомления автору {author.id} о отклике на пост {post.id}: {e}")

        return super().form_valid(form)

    def get_post(self):
        # Получаем post_id из URL-параметра
        return get_object_or_404(Post, id=self.kwargs['post_id'])

    def get_success_url(self):
        # Перенаправляем на страницу поста, к которому откликнулись
        return self.object.post.get_absolute_url()

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['post'] = self.get_post()  # 👈 Добавляем пост в контекст
        return context

class RegisterView(CreateView):
    form_class = RegisterForm
    template_name = 'registration/register.html'
    success_url = reverse_lazy('activate_account')

    def form_valid(self, form):
        print("✅ Форма валидна!")
        user = form.save()

        code = UserActivation.generate_code()
        UserActivation.objects.create(user=user, code=code)

        subject = force_str('Активация аккаунта на Объявлениях')
        message = force_str(f'Ваш код активации: {code}\n\nВведите его на сайте, чтобы завершить регистрацию.')
        from_email = settings.DEFAULT_FROM_EMAIL

        try:
            email = EmailMessage(
                subject=subject,
                body=message,
                from_email=from_email,
                to=[user.email],
            )
            email.encoding = 'utf-8'  # 👈 Гарантирует UTF-8
            email.send(fail_silently=False)
            messages.success(self.request, 'Код активации отправлен на ваш email.')
            logging.info(f"Письмо активации отправлено на {user.email}")
        except Exception as e:
            logging.error(f"Ошибка отправки письма активации для {user.email}: {e}")
            messages.error(self.request, f'Ошибка отправки письма: {str(e)}')

        self.request.session['temp_user_id'] = user.id
        return super().form_valid(form)

    def form_invalid(self, form):
        print("❌ Форма невалидна:", form.errors)
        return super().form_invalid(form)


def activate_account(request):
    if request.method == 'POST':
        code = request.POST.get('code')
        user_id = request.session.get('temp_user_id')

        if not user_id:
            messages.error(request, 'Сессия истекла. Попробуйте зарегистрироваться заново.')
            return redirect('register')

        try:
            user = CustomUser.objects.get(id=user_id)
            activation = UserActivation.objects.get(user=user, is_used=False)
        except Exception:
            messages.error(request, 'Неверный код или пользователь не найден.')
            return render(request, 'registration/activate.html')

        if code != activation.code:
            messages.error(request, 'Неверный код.')
            return render(request, 'registration/activate.html')

        if (timezone.now() - activation.created_at).total_seconds() > 600:
            messages.error(request, 'Код истёк. Зарегистрируйтесь заново.')
            return redirect('register')

        # Активируем пользователя
        user.is_active = True
        user.save()
        activation.is_used = True
        activation.save()

        del request.session['temp_user_id']
        login(request, user)
        messages.success(request, 'Аккаунт создан! Добро пожаловать!')
        return redirect('home')

    return render(request, 'registration/activate.html')


def resend_activation_code(request):
    user_id = request.session.get('temp_user_id')
    if not user_id:
        messages.error(request, 'Сессия истекла.')
        return redirect('register')

    try:
        user = CustomUser.objects.get(id=user_id)
        activation = UserActivation.objects.get(user=user, is_used=False)
        activation.code = UserActivation.generate_code()
        activation.created_at = timezone.now()
        activation.save()

        subject = force_str('Новый код активации на Объявлениях')  # 👈 force_str!
        message = force_str(f'Ваш новый код активации: {activation.code}\n\nВведите его на сайте, чтобы завершить регистрацию.')
        from_email = settings.DEFAULT_FROM_EMAIL

        # 👇 ЗАМЕНИЛИ send_mail → EmailMessage!
        email = EmailMessage(
            subject=subject,
            body=message,
            from_email=from_email,
            to=[user.email],
        )
        email.encoding = 'utf-8'  # 👈 КЛЮЧЕВОЙ!
        email.send(fail_silently=False)

        messages.success(request, 'Новый код отправлен на ваш email.')

    except Exception as e:
        logging.error(f"Ошибка отправки повторного письма для {user_id}: {e}")
        messages.error(request, f'Не удалось отправить письмо: {str(e)}')

    return redirect('activate_account')