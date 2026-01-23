from django.urls import path
from . import views

app_name = 'job_mongo'

urlpatterns = [
        path('test/', views.test, name='test'),

        path('visual/salary/', views.salaryAnalysisView, name='salaryAnalysis'),
        path('api/visual/salary/', views.salaryDataApi,name='salaryDataApi'),

        path('visual/welfare/', views.welfareAnalysisView, name='welfareview'),
        path('api/visual/welfare/', views.welfareDataApi, name='welfareapi'),

        path('visual/enterprise/', views.enterpriseAnalysisView, name='enterprise_view'),
        path('api/visual/enterprise/', views.enterpriseDataApi, name='enterprise_api'),

        path('visual/city-type/', views.cityTypeView, name='city_type_view'),
        path('api/visual/city-type/', views.cityTypeApi, name='city_type_api'),

        path('visual/education/', views.education_lens_view, name='visual_education'),
        path('api/visual/education-stats/', views.education_stats_api, name='api_education_stats'),

        path("favorite/toggle/<str:job_id>/", views.toggle_favorite, name="toggle_favorite"),

        path("list/",views.jobList,name="jobList"),
        path("api/list/", views.job_list, name="job_list"),

        path("api/favorites/", views.favorite_jobs, name="favorite_jobs"),
        path("favorites/",views.favorite,name="favorite"),


]

