from django.urls import path
from . import views

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('posts/create/', views.post_create, name='post_create'),
    path('posts/<int:pk>/edit/', views.post_edit, name='post_edit'),
    path('posts/<int:pk>/delete/', views.post_delete, name='post_delete'),
    path('posts/<int:pk>/send/', views.send_post, name='send_post'),
    path('posts/<int:pk>/send/confirm/', views.send_post_confirm, name='send_post_confirm'),
    path('posts/media/<int:media_id>/delete/', views.delete_media, name='delete_media'),
    path('scenarios/create/', views.scenario_create, name='scenario_create'),
    path('scenarios/<int:pk>/edit/', views.scenario_edit, name='scenario_edit'),
    path('scenarios/<int:pk>/start/', views.scenario_start, name='scenario_start'),
    path('scenarios/<int:pk>/delete/', views.scenario_delete, name='scenario_delete'),
]