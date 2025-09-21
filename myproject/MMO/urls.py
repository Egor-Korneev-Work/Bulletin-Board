from django.urls import path, include

from .views import PostsList, RegisterView, activate_account, resend_activation_code, profile, MyPostsView, \
    CreateResponseView, PostCreate, PostDetail, PostUpdate
from django.contrib.auth import views as auth_views

urlpatterns = [
    path('', PostsList.as_view(), name = 'home'),
    path('<int:pk>', PostDetail.as_view(), name = 'post_detail'),
    path('create/', PostCreate.as_view(), name='create_post'),
    path('posts/<int:pk>/edit/', PostUpdate.as_view(), name='post_update'),
    path('profile/', profile, name='profile'),
    path('my-posts/', MyPostsView.as_view(), name='my_posts'),
    path('post/<int:post_id>/response/', CreateResponseView.as_view(), name='create_response'),
    path('accounts/login/', auth_views.LoginView.as_view(template_name='registration/login.html'), name='login'),
    path('accounts/logout/', auth_views.LogoutView.as_view(template_name='registration/logout.html',next_page='home'), name='logout'),
    path('register/', RegisterView.as_view(), name='register'),
    path('activate/', activate_account, name='activate_account'),
    path('resend-code/', resend_activation_code, name='resend_activation_code'),
]

