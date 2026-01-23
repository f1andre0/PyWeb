from django.urls import path

from . import views

app_name = 'chat'

urlpatterns = [
# 首页与分页
    path('<room_name>/', views.chat, name='chat'),
]
