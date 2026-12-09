from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path
from . import views

urlpatterns = [
    path('show/<int:pk>/join/', views.join_show, name='join_show'),
    path('show/<int:pk>/leave/', views.leave_show, name='leave_show'),
    path('show/<int:pk>/remind/', views.send_my_reminder, name='send_my_reminder'),
    path('', views.catalog, name='catalog'),
    path('film/<int:pk>/', views.detail, name='detail'),
    path('film/<int:pk>/review/', views.add_review, name='add_review'),
    path('film/<int:pk>/watchlist/', views.toggle_watchlist, name='toggle_watchlist'),
    path('ranking/', views.ranking, name='ranking'),
    path('register/', views.register, name='register'),
    path('login/', LoginView.as_view(), name='login'),
    path('logout/', LogoutView.as_view(), name='logout'),
    path('profile/', views.profile, name='profile'),
    path('profile/email/', views.update_email, name='update_email'),
]
