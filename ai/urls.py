from django.urls import path

from . import views

app_name = "ai"

urlpatterns = [
    path('accommodate/',views.accommodateView,name='accommodate'),
    path('predict/',views.predictView,name='predict'),

    path('api/sessions/', views.session_list_view, name='session_list'),
    path('api/sessions/<int:session_id>/messages/', views.session_detail_view, name='session_detail'),

    path("interview/",views.interview,name="interview"),
    path("resume/",views.resume,name="resume"),
    path("career/",views.career,name="career"),

    # path('api/recommend/', views.recommend_endpoint, name='recommend'),
    # path('api/predict_salary/', views.predict_salary_endpoint, name='predict_salary'),
    # path('api/ai_analysis', views.ai_analysis_endpoint, name='ai_analysis'),

]