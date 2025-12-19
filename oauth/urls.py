from django.urls import path
from . import views

app_name = "oauth"

urlpatterns = [
    path('authorize/', views.authorize, name='authorize'),
    path('requireemail/<int:oauthid>/', views.RequireEmailView.as_view(), name='require_email'),
    path('emailconfirm/<int:id>/<str:sign>/', views.emailconfirm, name='email_confirm'),
    path('bindsuccess/<int:oauthid>/', views.bindsuccess, name='bindsuccess'),
    path('oauthlogin/', views.oauthlogin, name='oauthlogin'),
]