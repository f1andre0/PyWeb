"""
URL configuration for LGweb project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, re_path, include
from django.http import JsonResponse
from django.conf.urls.static import static
from django.conf import settings
from article.views import LinkListView
from haystack.views import SearchView
from article.forms import SafeSearchForm  # 记得导入刚才定义的 Form
from article.views import elasticSearch,article_suggest

import time

from LGweb.admin_site import admin_site, webUserAdmin_site

from servermanager.sse import SseConsumer



def health_check(request):
    """
    健康检查接口
    简单返回服务健康状态
    """
    return JsonResponse({
        'status': 'healthy',
        'timestamp': time.time()
    })


handler404 = 'article.views.page_not_found_view'
handler500 = 'article.views.server_error_view'
handler403 = 'article.views.permission_denied_view'

urlpatterns = [
    re_path(r'^admin/', admin_site.urls),
    re_path(r'^useradmin/', webUserAdmin_site.urls),
    path('health/', health_check, name='health_check'),
    re_path(r'', include('accounts.urls', namespace='account')),
    path('oauth/', include('oauth.urls')),
    path('article/', include('article.urls', namespace='article')),
    re_path(r'', include('owntracks.urls', namespace='owntracks')),
    re_path(r'', include('comments.urls', namespace='comment')),

    path('ai/', include('ai.urls', namespace='ai')),

    path('server/',include('servermanager.urls', namespace='server')),

    path('job/',include('job_mongo.urls'),name='job_mongo'),

    path('search/', SearchView(
        form_class=SafeSearchForm  # 告诉 Haystack 使用你的安全表单
    ), name='haystack_search'),

    path('chat/',include('chat.urls',namespace='chat')),

    # path('esearch/', elasticSearch, name='elasticsearch'),

    # path('esuggest/', article_suggest, name='article_suggest'),

    path('lixiaoyue/',include('lixiaoyue.urls',namespace='lixiaoyue')),


    # 友情链接页
    path('links/',
         LinkListView.as_view(),
         name='links'
         ),


]

# 开发环境下提供媒体文件服务
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
