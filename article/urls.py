from django.urls import path
from django.views.decorators.cache import cache_page

from . import views

app_name = "article"
urlpatterns = [
# 首页与分页
path('', views.IndexView.as_view(), name='index'),

path('page/<int:page>/', views.IndexView.as_view(), name='index_page'),

# 文章详情页
path('article/<int:year>/<int:month>/<int:day>/<int:article_id>.html/',
     views.ArticleDetailView.as_view(),
     name='detailbyid'
     ),

# 分类页与分页
path('category/<slug:category_name>.html/',
     views.CategoryDetailView.as_view(),
     name='category_detail'
     ),

path('category/<slug:category_name>/<int:page>.html/',
     views.CategoryDetailView.as_view(),
     name='category_detail_page'
     ),

# 作者页与分页
# 默认 <author_name> 是 str 类型，但可能包含空格、特殊字符（如 张三 或 john doe），导致 URL 无效或难以处理
path('author/<author_name>.html/',
     views.AuthorDetailView.as_view(),
     name='author_detail'
     ),

path('author/<author_name>/<int:page>.html/',
     views.AuthorDetailView.as_view(),
     name='author_detail_page'
     ),

# 标签页与分页
path('tag/<slug:tag_name>.html/',
     views.TagDetailView.as_view(),
     name='tag_detail'
     ),

path('tag/<slug:tag_name>/<int:page>.html/',
     views.TagDetailView.as_view(),
     name='tag_detail_page'
     ),

# 归档页（带缓存）
path('archives.html/',
     cache_page(60 * 60)(views.ArchivesView.as_view()),
     name='archives'
     ),


# 文件上传接口
path('upload/', views.fileupload, name='upload'),

# 清除缓存接口
path('clean/', views.clean_cache_view, name='clean'),


]