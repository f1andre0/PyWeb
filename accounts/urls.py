from django.urls import path

from . import views

app_name = "account"

urlpatterns = [
    path('login/', views.LoginView.as_view(), name='login'),
    path('register/', views.RegisterView.as_view(), name='register'),
    path('logout/', views.LogoutView.as_view(),name='logout'),
    path('account/result/', views.account_result, name='result'),
    path('forgetPasswordCode/', views.ForgetPasswordEmailCode.as_view(), name='send_forget_password_code'),
    path('forget-password-api/', views.forget_password_api, name='forget_password_api'),
    path('', views.homePage, name='mainPage'),
    path('interface/', views.interface, name='interface'),
]
