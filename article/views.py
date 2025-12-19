import logging
import os
import uuid

from django.conf import settings
from django.core.paginator import Paginator
from django.http import HttpResponse, HttpResponseForbidden
from django.shortcuts import get_object_or_404
from django.shortcuts import render
from django.templatetags.static import static
from django.utils import timezone

from django.contrib.auth.decorators import user_passes_test

from django.views.decorators.csrf import csrf_exempt

from django.views.generic.detail import DetailView
from django.views.generic.list import ListView

from haystack.views import SearchView

from article.models import Article, Category, LinkShowType, Links, Tag
from comments.forms import CommentForm
from LGweb.plugin_manage import hooks
from LGweb.plugin_manage.hook_constants import ARTICLE_CONTENT_HOOK_NAME

from LGweb.utils import cache, get_blog_setting, get_sha256

logger = logging.getLogger(__name__)

class ArticleListView(ListView):
    """文章列表基类"""
    # 内置属性
    template_name = 'article/article_index.html' # template_name属性用于指定使用哪个模板进行渲染
    context_object_name = 'article_list' # context_object_name属性用于给上下文变量取名（在模板中使用该名字）
    paginate_by = settings.PAGINATE_BY
    page_kwarg = 'page' # URL中页码参数名, 用于从 `kwargs` 或 `GET` 中读取页码

    # 自定义属性
    link_type = LinkShowType.L
    page_type = ''  # 标识 页面类型，分类目录或标签列表等

    @property
    def page_number(self):
        """安全地从URL中获取当前页码, 默认返回1"""
        page_kwarg = self.page_kwarg
        page = self.kwargs.get(page_kwarg) or self.request.GET.get(page_kwarg) or 1
        try:
            return int(page)
        except (TypeError, ValueError):
            return 1

    def get_view_cache_key(self):
        """得到缓存key"""
        page = self.page_number
        return f"view_cache_page_{page}"

    def get_queryset_cache_key(self):
        """
        子类重写.获得当前需要查询的queryset的缓存key
        """
        raise NotImplementedError()

    def get_queryset_data(self):
        """
        子类重写.获取当前需要查询的queryset的数据
        """
        raise NotImplementedError()

    def get_queryset_from_cache(self, cache_key):
        """得到/缓存当前页面查询的列表数据"""
        value = cache.get(cache_key)
        if value:
            logger.info('get view cache.key:{key}'.format(key=cache_key))
            return value
        else:
            article_list = list(self.get_queryset_data()) # 缓存 QuerySet 有风险 故list
            cache.set(cache_key, article_list,timeout=60*10) # 60s
            logger.info('set view cache.key:{key}'.format(key=cache_key))
            return article_list

    # 内置功能函数
    def get_queryset(self):
        """
        重写默认，先查缓存，未命中再查库
        返回给模板查询得到的数据列表
        """
        key = self.get_queryset_cache_key()
        value = self.get_queryset_from_cache(key)
        return value

    def get_context_data(self, **kwargs):
        """传递给模板的上下文变量"""
        kwargs['linktype'] = self.link_type
        return super(ArticleListView, self).get_context_data(**kwargs)


class IndexView(ArticleListView):
    """首页"""
    # 友情链接类型
    link_type = LinkShowType.I

    def get_queryset_data(self):
        """首页要显示的文章集合"""
        article_list = Article.objects.filter(type='a', status='p')
        return article_list

    def get_queryset_cache_key(self):
        """
        为首页构建缓存 key,
        key : index_1
        """
        cache_key = 'index_{page}'.format(page=self.page_number)
        return cache_key

class CategoryDetailView(ArticleListView):
    """显示某个分类（及其子分类）下的所有文章"""
    page_type = "分类目录归档"

    def get_queryset_data(self):
        """
        获取分类下的所有数据
        """
        slug = self.kwargs['category_name']
        category = get_object_or_404(Category, slug=slug)
        categoryname = category.name
        self.categoryname = categoryname # 。将查询到的分类名称存为实例属性

        categorynames = list(map(lambda c: c.name, category.get_sub_categorys())) # 子分类对象列表转换成一个包含所有子分类名称的列表
        categorynames.append(categoryname) # 保证当前分类的也被包括进去

        article_list = Article.objects.filter(category__name__in=categorynames, status='p') # 只有发布的才展示

        return article_list

    def get_queryset_cache_key(self):
        """为分类页面生成唯一的缓存键"""
        slug = self.kwargs['category_name']
        category = get_object_or_404(Category, slug=slug)

        categoryname = category.name
        self.categoryname = categoryname

        cache_key = 'category_list_{categoryname}_{page}'.format(categoryname=categoryname, page=self.page_number)

        return cache_key

    def get_context_data(self, **kwargs):
        categoryname = self.categoryname
        try:
            categoryname = categoryname.split('/')[-1] # 处理可能存在的多级分类路径,只取最后一部分。
        except BaseException:
            pass
        kwargs['page_type'] = CategoryDetailView.page_type
        kwargs['tag_name'] = categoryname
        return super(CategoryDetailView, self).get_context_data(**kwargs)


class AuthorDetailView(ArticleListView):
    """作者详情页"""
    page_type = '作者文章归档'

    def get_queryset_cache_key(self):
        from uuslug import slugify
        author_name = slugify(self.kwargs['author_name'])
        cache_key = 'author_{author_name}_{page}'.format(author_name=author_name, page=self.page_number)
        return cache_key

    def get_queryset_data(self):
        author_name = self.kwargs['author_name']
        article_list = Article.objects.filter(author__username=author_name, type='a', status='p')
        return article_list

    def get_context_data(self, **kwargs):
        author_name = self.kwargs['author_name']
        kwargs['page_type'] = AuthorDetailView.page_type
        kwargs['tag_name'] = author_name
        return super(AuthorDetailView, self).get_context_data(**kwargs)


class TagDetailView(ArticleListView):
    """显示某个标签下的所有文"""
    page_type = '分类标签归档'

    def get_queryset_data(self):
        slug = self.kwargs['tag_name'] # 通过slug获取Tag对象
        tag = get_object_or_404(Tag, slug=slug)

        tag_name = tag.name
        self.name = tag_name

        article_list = Article.objects.filter(tags__name=tag_name, type='a', status='p')
        return article_list

    def get_queryset_cache_key(self):
        slug = self.kwargs['tag_name']
        tag = get_object_or_404(Tag, slug=slug)

        tag_name = tag.name
        self.name = tag_name

        cache_key = 'tag_{tag_name}_{page}'.format(tag_name=tag_name, page=self.page_number)
        return cache_key

    def get_context_data(self, **kwargs):
        # tag_name = self.kwargs['tag_name']
        tag_name = self.name
        kwargs['page_type'] = TagDetailView.page_type
        kwargs['tag_name'] = tag_name
        return super(TagDetailView, self).get_context_data(**kwargs)


class ArchivesView(ArticleListView):
    """文章归档页面, 展示所有文章"""
    page_type = '文章归档'
    paginate_by = None
    page_kwarg = None
    template_name = 'article/article_archives.html'

    def get_queryset_data(self):
        return Article.objects.filter(status='p').all()

    def get_queryset_cache_key(self):
        cache_key = 'archives'
        return cache_key


class LinkListView(ListView):
    model = Links
    template_name = 'article/links_list.html'

    def get_queryset(self):
        return Links.objects.filter(is_enable=True)


class ArticleDetailView(DetailView):
    """文章详情页面"""
    template_name = 'article/article_detail.html'
    model = Article
    pk_url_kwarg = 'article_id'
    context_object_name = "article"

    def get_context_data(self, **kwargs):

        comment_form = CommentForm()

        # 得到评论列表, 筛选出顶级评论
        article_comments = self.object.comment_list()
        parent_comments = article_comments.filter(parent_comment=None)

        # 创建一个分页器对象。注意，它只对顶级评论进行分页
        blog_setting = get_blog_setting()
        paginator = Paginator(parent_comments, blog_setting.article_comment_count)
        page = self.request.GET.get('comment_page', '1') # 从 URL 的查询参数中获取当前评论的页码，默认为 1

        # 确保页数是一个有效数字
        if not page.isnumeric():
            page = 1
        else:
            page = int(page)
            if page < 1:
                page = 1
            if page > paginator.num_pages:
                page = paginator.num_pages

        # 上下页分页对象
        p_comments = paginator.page(page) #  获取当前页的评论对象
        next_page = p_comments.next_page_number() if p_comments.has_next() else None
        prev_page = p_comments.previous_page_number() if p_comments.has_previous() else None

        # 构建分页链接
        # ?comment_page={next_page}: 追加评论页码的查询参数
        # URL 的锚点#, 确保用户点击分页链接后，页面加载会直接滚动到评论列表区域，而不是页面顶部
        if next_page:
            kwargs['comment_next_page_url'] = self.object.get_absolute_url() + f'?comment_page={next_page}#commentlist-container'
        if prev_page:
            kwargs['comment_prev_page_url'] = self.object.get_absolute_url() + f'?comment_page={prev_page}#commentlist-container'

        # 向上下文添加变量
        kwargs['form'] = comment_form  # 评论发布表单
        kwargs['article_comments'] = article_comments  # 所有评论
        kwargs['p_comments'] = p_comments  # 所有顶级评论列表
        kwargs['comment_count'] = len(article_comments) if article_comments else 0 # 评论数量
        kwargs['next_article'] = self.object.next_article
        kwargs['prev_article'] = self.object.prev_article
        context = super(ArticleDetailView, self).get_context_data(**kwargs)
        article = self.object

        # 文章推荐插件启动
        from LGweb.plugin_manage.hook_constants import ARTICLE_DETAIL_LOAD
        hooks.run_action(ARTICLE_DETAIL_LOAD, article=article, context=context, request=self.request)

        # Action Hook, 通知插件"文章详情已获取", 浏览数加一
        hooks.run_action('after_article_body_get', article=article, request=self.request)
        return context

@csrf_exempt
def fileupload(request):
    """
    该方法需自己写调用端来上传图片，该方法仅提供图床功能
    :param request:
    :return:
    """
    if request.method == 'POST':
        sign = request.GET.get('sign', None)
        if not sign:
            return HttpResponseForbidden()
        if not sign == get_sha256(get_sha256(settings.SECRET_KEY)):
            return HttpResponseForbidden()
        response = []
        for filename in request.FILES:
            timestr = timezone.now().strftime('%Y/%m/%d')
            imgextensions = ['jpg', 'png', 'jpeg', 'bmp']
            fname = u''.join(str(filename))
            isimage = len([i for i in imgextensions if fname.find(i) >= 0]) > 0
            base_dir = os.path.join(settings.STATICFILES, "files" if not isimage else "image", timestr)
            if not os.path.exists(base_dir):
                os.makedirs(base_dir)
            savepath = os.path.normpath(os.path.join(base_dir, f"{uuid.uuid4().hex}{os.path.splitext(filename)[-1]}"))
            if not savepath.startswith(base_dir):
                return HttpResponse("only for post")
            with open(savepath, 'wb+') as wfile:
                for chunk in request.FILES[filename].chunks():
                    wfile.write(chunk)
            if isimage:
                from PIL import Image
                image = Image.open(savepath)
                image.save(savepath, quality=20, optimize=True)
            url = static(savepath)
            response.append(url)
        return HttpResponse(response)

    else:
        return HttpResponse("only for post")


# 错误信号处理器
def page_not_found_view(request,exception,template_name='article/error_page.html'):
    if exception:
        logger.error(exception)
    url = request.get_full_path() # 获取用户尝试访问的完整 URL 路径
    return render(
        request,
        template_name,
        context={
            'message': 'Sorry, the page you requested is not found, please click the home page to see other?',
            'statuscode': '404'
        },
        status=404
    )


def server_error_view(request, template_name='article/error_page.html'):
    return render(
        request,
        template_name,
        context={
            'message': 'Sorry, the server is busy, please click the home page to see other?',
            'statuscode': '500'
        },
        status=500
    )


def permission_denied_view(request,exception,template_name='article/error_page.html'):
    if exception:
        logger.error(exception)
    return render(
        request,
        template_name,
        context={
            'message': 'Sorry, you do not have permission to access this page?',
            'statuscode': '403'
        },
        status=403
    )

def is_superuser(user):
    """检查用户是否为超级用户"""
    return user.is_superuser

@user_passes_test(is_superuser)
def clean_cache_view(request):
    cache.clear()
    return HttpResponse('ok')



from .documents import ArticleDocument
def elasticSearch(request):

    # 查询参数的构建
    keyword = request.GET.get("q", "").strip()
    category = request.GET.get("category")
    author = request.GET.get("author")
    # 验证Page合法性
    try:
        page = int(request.GET.get("page", 1))
        if page < 1:
            page = 1
    except (ValueError, TypeError):
        page = 1

    # 初始化 Search 对象
    s = ArticleDocument.search()
    # 构建查询
    if keyword:
        s = s.query(
            "multi_match",
            query=keyword,
            fields=[
                "title",
                "body",
                "category_name",
                "author_username",
            ],
            analyzer="ik_smart",
            fuzziness = "AUTO"
        )
        # # 高亮
        # s = s.highlight(
        #     "title",
        #     pre_tags=["<span class='text-red-500'>"],
        #     post_tags=["</span>"]
        # )
        # s = s.highlight(
        #     "body",
        #     fragment_size=150,
        #     pre_tags=["<span class='text-red-500'>"],
        #     post_tags=["</span>"]
        # )

    filters = {}

    # 分类过滤
    if category:
        filters['category'] = category
        s = s.exclude("term",  **{"category_name.keyword": category})

    # 作者过滤
    if author:
        filters['author'] = author
        s = s.exclude("term", **{"author_username.keyword": author})

    # 分页处理
    page_size = 10 # 每页个数
    start = (page - 1) * page_size
    end = start + page_size

    results = s[start:end].execute()

    # 总数
    total = results.hits.total.value

    hits = []
    for hit in results:
        d = hit.to_dict()
        if hasattr(hit.meta, "highlight"):
            d["highlight"] = hit.meta.highlight.to_dict()
        hits.append(d)

    articles = []
    # 1. 拿到 ES 返回的所有 ID
    article_ids = [hit.meta.id for hit in results]

    # 2. 查出数据库对象
    articles_queryset = Article.objects.filter(pk__in=article_ids)

    # 3. 转成字典 { "13": Article对象 } (键也就是字符串了)
    articles_dict = {str(a.pk): a for a in articles_queryset}

    for hit in results:
        es_id = hit.meta.id

        # 这一行 if 既解决了类型匹配，又防止了 KeyError
        if es_id in articles_dict:
            article_obj = articles_dict[es_id]

            articles.append(article_obj)

    # 文章权重排序
    # article_ids = [hit.meta.id for hit in results]
    # articles = list(Article.objects.filter(pk__in=article_ids))
    # id_order = {pk: i for i, pk in enumerate(article_ids)}
    # articles = sorted(articles, key=lambda a: id_order[str(a.pk)])

    context = {
        "keyword": keyword,
        # "results": hits,
        "articles": articles,
        "total": total,
        "page": page,
        "pages": (total + page_size - 1) // page_size,
        "filters": filters,
    }

    return render(request, "search/esearch.html", context)


from django.http import JsonResponse

# views.py
from django.http import JsonResponse
from .documents import ArticleDocument


def article_suggest(request):
    q = request.GET.get("q", "").strip()
    if not q:
        return JsonResponse({"suggestions": []})

    s = ArticleDocument.search()
    s = s.suggest(
        "article-suggest",
        q,
        completion={
            "field": "suggest",
            "skip_duplicates": True,  # <--- 关键：让 ES 帮你去重
            "size": 5,  # 限制返回数量
            "fuzzy": {  # 建议加上模糊匹配，防止输错一个字母搜不到
                "fuzziness": "AUTO"
            }
        }
    )

    try:
        response = s.execute()
        results = []

        # 安全获取建议列表
        if hasattr(response, 'suggest') and 'article-suggest' in response.suggest:
            for entry in response.suggest["article-suggest"]:
                for option in entry.options:
                    results.append(option.text)

    except Exception as e:
        print(f"Suggest Error: {e}")
        results = []

    return JsonResponse({"suggestions": results})


