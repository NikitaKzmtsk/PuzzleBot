from django.contrib import admin
from django.urls import path, include
from django.contrib.auth import views as auth_views
from django.conf import settings
from django.conf.urls.static import static
from posts.views import logout_view, register

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('posts.urls')),
    path('bots/', include('botmanager.urls')),
    path('webhook/<str:bot_token>/', include('botmanager.urls')),
    path('accounts/login/', auth_views.LoginView.as_view(), name='login'),
    path('accounts/logout/', logout_view, name='logout'),
    path('accounts/register/', register, name='register'),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)