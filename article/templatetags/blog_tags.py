import hashlib
import logging
import random
import urllib

from django import template
from django.conf import settings
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.template.defaultfilters import stringfilter
from django.templatetags.static import static
from django.urls import reverse
from django.utils.safestring import mark_safe

from article.models import Article, Category, Tag, Links, SideBar, LinkShowType
from comments.models import Comment
from LGweb.utils import CommonMarkdown, sanitize_html
from LGweb.utils import cache
from LGweb.utils import get_current_site
from oauth.models import OAuthUser
from LGweb.plugin_manage import hooks

from LGweb.utils import get_blog_setting

from LGweb.utils import _formatter
from django.utils.text import Truncator

logger = logging.getLogger(__name__)

register = template.Library()


@register.simple_tag
def pygments_css():
    base = _formatter.get_style_defs('.highlight')

    custom = r"""
    /* 1. 外层壳：负责固定按钮、整体圆角、整体阴影 */
    .code-wrapper {
        position: relative;
        display: block;
        width: 100%;
        margin: 20px 0;
        border-radius: 12px;
        background: #f8f9fa;         /* 兜底背景 */
        box-shadow: 0 4px 16px rgba(0,0,0,0.07);
    }

    /* 2. 滚动层：只负责滚动，背景设为透明 */
    .highlight-container {
        width: 100%;
        overflow: auto;              /* 滚动条只出现在这里 */
        -webkit-overflow-scrolling: touch;
        background: transparent !important; /* 关键！背景透明，透出内部 pre 的颜色 */
        border-radius: 12px;         /* 保持圆角 */
        padding: 0;
        margin: 0;
    }

    /* 3. 代码内容：负责真正的背景色 (解决横向滚动白边问题) */
    .highlight pre {
        display: block !important;
        width: 100% !important;
        min-width: fit-content !important; /* 关键！让宽度随内容撑开 */
        margin: 0 !important;
        padding: 18px 90px 18px 18px !important; /* 右侧 90px 留给按钮 */

        background: #f8f9fa !important;    /* 关键！背景色加在这里，随内容延伸 */

        font-size: 15px !important;
        line-height: 1.7 !important;
        white-space: pre !important;
        box-sizing: border-box !important;
        border-radius: 12px;
        font-family: 'Menlo', 'Monaco', 'Consolas', monospace !important;
    }

    /* 4. 复制按钮：相对于 code-wrapper 定位，永不跟随滚动 */
    .copy-btn {
        position: absolute;
        top: 10px;
        right: 14px;
        padding: 6px 12px;
        font-size: 12px;
        background: rgba(50,130,180,0.92);
        color: white;
        border: none;
        border-radius: 6px;
        cursor: pointer;
        z-index: 100;
        opacity: 0;
        transition: opacity 0.25s ease, background 0.2s;
        white-space: nowrap;
    }

    /* 只有鼠标悬浮在外壳上时，按钮才显示 */
    .code-wrapper:hover .copy-btn {
        opacity: 1;
    }

    .copy-btn.copied {
        background: #52c41a !important;
    }

    /* --- 以下为辅助样式 (行号等) --- */

    /* 行号样式 */
    .highlight pre span:not([class]):not(:empty) {
        display: inline-block !important;
        min-width: 3em !important;
        padding-right: 36px !important;
        margin-right: 16px !important;
        text-align: right !important;
        color: #999 !important;
        user-select: none !important;
        border-right: 1px solid #eee;
        font-weight: 500;
    }

    /* 高亮当前行 */
    .highlight pre span:hover {
        background: rgba(255, 215, 0, 0.15) !important;
    }
    """

    return mark_safe(f"<style>{base}\n{custom}</style>")



@register.simple_tag(takes_context=True)
def head_meta(context):
    """
    调用 head_meta 钩子，返回所有插件或系统生成的 meta 标签、SEO 标签或结构化数据。
    mark_safe 确保返回 HTML 不被转义
    """
    return mark_safe(hooks.apply_filters('head_meta', '', context))

# 时间格式化
@register.simple_tag
def timeformat(data):
    try:
        return data.strftime(settings.TIME_FORMAT)
    except Exception as e:
        logger.error(e)
        return ""

@register.simple_tag
def datetimeformat(data):
    """返回格式化时间"""
    try:
        return data.strftime(settings.DATE_TIME_FORMAT)
    except Exception as e:
        logger.error(e)
        return ""


@register.filter()
@stringfilter
def custom_markdown(content):
    """
    通用markdown过滤器，应用文章内容插件
    将 Markdown 文本转换为 HTML。
    应用文章内容插件（如外部链接处理、图片优化）。
    使用 ARTICLE_CONTENT_HOOK_NAME 钩子统一处理文章内容
    """
    html_content = CommonMarkdown.get_markdown(content)

    # 然后应用插件过滤器优化HTML
    from LGweb.plugin_manage import hooks
    from LGweb.plugin_manage.hook_constants import ARTICLE_CONTENT_HOOK_NAME

    optimized_html = hooks.apply_filters(ARTICLE_CONTENT_HOOK_NAME, html_content)

    return mark_safe(optimized_html)


@register.filter()
@stringfilter
def sidebar_markdown(content):
    """仅 Markdown → HTML，不应用插件优化"""
    html_content = CommonMarkdown.get_markdown(content)
    return mark_safe(html_content)


@register.simple_tag(takes_context=True)
def render_article_content(context, article, is_summary=False):
    """
    渲染文章内容，包含完整的上下文信息供插件使用
    Args:
        context: 模板上下文
        article: 文章对象
        is_summary: 是否显示文章的摘要, 由调用方选择是否启用, (首页: 摘要; 详情: 全文)
    """

    # 如果文章没有正文显示为空
    if not article or not hasattr(article, 'body'):
        return ''

    raw_body = article.body
    html_content = ""

    if is_summary:
        setting = get_blog_setting()
        limit_length = setting.article_sub_length

        # 1. 定义明确的分隔符 (确保不为空!)
        SEPARATOR = ''

        # 2. 这里的判断必须非常严谨：
        # 先判断 SEPARATOR 是否存在且不为空，再判断它是否在文章里
        if SEPARATOR and SEPARATOR in raw_body:
            # 安全切割
            summary_markdown = raw_body.split(SEPARATOR)[0]
            html_content = CommonMarkdown.get_markdown(summary_markdown)

        else:
            # 没有手动分隔符的情况，走自动截断逻辑
            full_html = CommonMarkdown.get_markdown(raw_body)

            # 使用 Django 的 Truncator 进行智能 HTML 截断
            html_content = Truncator(full_html).chars(limit_length, html=True)

    else:
        # 详情页逻辑
        html_content = CommonMarkdown.get_markdown(raw_body)

    # 应用插件过滤器，传递完整的上下文
    from LGweb.plugin_manage import hooks
    from LGweb.plugin_manage.hook_constants import ARTICLE_CONTENT_HOOK_NAME

    # 获取request对象
    request = context.get('request')

    # 插件钩子的回调函数
    # 应用所有文章内容相关的插件
    # 注意：摘要模式下某些插件（如版权声明）可能不适用
    # 所加插件功能: 文章版权, 外部链接优化, 图片懒加载, seo优化, 阅读时间计算,
    optimized_html = hooks.apply_filters(
        ARTICLE_CONTENT_HOOK_NAME,
        html_content,
        article=article,
        request=request,
        context=context,
        is_summary=is_summary  # 传递摘要标志，插件可以据此调整行为
    )

    return mark_safe(sanitize_html(optimized_html))

@register.simple_tag
def get_markdown_toc(content):
    from LGweb.utils import CommonMarkdown
    body, toc = CommonMarkdown.get_markdown_with_toc(content)
    return mark_safe(sanitize_html(toc))


@register.filter()
@stringfilter
def comment_markdown(content):
    content = CommonMarkdown.get_markdown(content)
    return mark_safe(sanitize_html(content))


@register.inclusion_tag('article/tags/breadcrumb.html')
def load_breadcrumb(article):
    """
    获得文章所处面包屑分级
    """
    names = article.get_category_tree() # 得到当前文章分类和父级分类

    blogsetting = get_blog_setting()

    site = get_current_site().domain # 网站域名
    names.append((blogsetting.site_name, '/'))
    names = names[::-1]

    return {
        'names': names,
        'title': article.title,
        'count': len(names) + 1 # +1用于追加标题
    }

@register.inclusion_tag('article/tags/sidebar.html')
def load_sidebar(user, linktype):
    """
    cache式侧边栏
    """
    # 检查缓存
    value = cache.get("sidebar" + linktype)
    if value:
        value['user'] = user
        return value

    # 加载数据（如果无缓存）
    else:
        logger.info('load sidebar')
        blogsetting = get_blog_setting()

        # 默认有最近文章
        recent_articles = Article.objects.filter(status='p')[:blogsetting.sidebar_article_count]

        # 获取所有分类
        sidebar_categorys = Category.objects.all()

        # 获取启用的额外侧边栏，按序列排序
        extra_sidebars = SideBar.objects.filter(is_enable=True).order_by('sequence')

        # 查询已发布文章，按浏览量降序，取前N条
        most_read_articles = Article.objects.filter(status='p').order_by('-views')[:blogsetting.sidebar_article_count]

        # 文章日期归档
        dates = Article.objects.datetimes('creation_time', 'month', order='DESC')

        # 获取启用的链接，过滤显示类型为当前linktype 或'A':全部显示
        links = Links.objects.filter(is_enable=True).filter(Q(show_type=str(linktype)) | Q(show_type=LinkShowType.A))

        # 获取已审核评论，按ID降序，取前N条
        commment_list = Comment.objects.filter(is_enable=True).order_by('-id')[:blogsetting.sidebar_comment_count]

        # 标签云 计算字体大小
        # 根据总数计算出平均值 大小为 (数目/平均值)*步长
        increment = 5
        tags = Tag.objects.all() # 获取所有标签
        sidebar_tags = None
        if tags and len(tags) > 0:
            s = [t for t in [(t, t.get_article_count()) for t in tags] if t[1]]  # 只保留有文章的标签
            count = sum([t[1] for t in s])
            dd = 1 if (count == 0 or not len(tags)) else count / len(tags) # 计算平均文章数dd
            import random
            #  为每个标签生成元组：(标签, 文章数, 计算字体大小)，字体大小 = (文章数 / 平均) * 5 + 10
            sidebar_tags = list(map(lambda x: (x[0], x[1], (x[1] / dd) * increment + 10), s))
            random.shuffle(sidebar_tags) # 随机打乱标签列表（用于标签云的随机显示）

        value = {
            'recent_articles': recent_articles,
            'sidebar_categorys': sidebar_categorys,
            'most_read_articles': most_read_articles,
            'article_dates': dates,
            'sidebar_comments': commment_list,
            'sidebar_links': links,
            'show_google_adsense': blogsetting.show_google_adsense,
            'google_adsense_codes': blogsetting.google_adsense_codes,
            'open_site_comment': blogsetting.open_site_comment,
            'show_gongan_code': blogsetting.show_gongan_code,
            'sidebar_tags': sidebar_tags,
            'extra_sidebars': extra_sidebars
        }
        cache.set("sidebar" + linktype, value, 60)
        logger.info('set sidebar cache.key:{key}'.format(key="sidebar" + linktype))
        value['user'] = user
        return value

@register.inclusion_tag('article/tags/article_meta_info.html')
def load_article_metas(article, user):
    """
    获得文章meta信息
    """
    return {
        'article': article,
        'user': user
    }

# 列表页分页逻辑
@register.inclusion_tag('article/tags/article_pagination.html')
def load_pagination_info(page_obj, page_type, tag_name):

    previous_url = ''
    next_url = ''

    # 如果不是归档页
    if page_type == '':
        if page_obj.has_next():
            next_number = page_obj.next_page_number()
            next_url = reverse('article:index_page', kwargs={'page': next_number})

        if page_obj.has_previous():
            previous_number = page_obj.previous_page_number()
            previous_url = reverse(
                'article:index_page', kwargs={'page': previous_number})

    if page_type == '分类标签归档':
        tag = get_object_or_404(Tag, name=tag_name)

        if page_obj.has_next():
            next_number = page_obj.next_page_number()
            next_url = reverse(
                'article:tag_detail_page',
                kwargs={
                    'page': next_number,
                    'tag_name': tag.slug
                }
            )

        if page_obj.has_previous():
            previous_number = page_obj.previous_page_number()
            previous_url = reverse(
                'article:tag_detail_page',
                kwargs={
                    'page': previous_number,
                    'tag_name': tag.slug
                }
            )

    if page_type == '作者文章归档':

        if page_obj.has_next():
            next_number = page_obj.next_page_number()
            next_url = reverse(
                'article:author_detail_page',
                kwargs={
                    'page': next_number,
                    'author_name': tag_name
                }
            )
        if page_obj.has_previous():
            previous_number = page_obj.previous_page_number()
            previous_url = reverse(
                'article:author_detail_page',
                kwargs={
                    'page': previous_number,
                    'author_name': tag_name
                }
            )

    if page_type == '分类目录归档':

        category = get_object_or_404(Category, name=tag_name)

        if page_obj.has_next():
            next_number = page_obj.next_page_number()
            next_url = reverse(
                'article:category_detail_page',
                kwargs={
                    'page': next_number,
                    'category_name': category.slug
                }
            )

        if page_obj.has_previous():
            previous_number = page_obj.previous_page_number()
            previous_url = reverse(
                'article:category_detail_page',
                kwargs={
                    'page': previous_number,
                    'category_name': category.slug
                }
            )

    return {
        'previous_url': previous_url,
        'next_url': next_url,
        'page_obj': page_obj
    }


@register.inclusion_tag('article/tags/article_info.html')
def load_article_detail(article, isindex, user):
    """
    加载文章详情
    :param article: 展示对应详情页的文章
    :param isindex:是否列表页，若是列表页只显示摘要
    :param user: 文章对应作者
    :return: 参数, 返回给模板进行渲染
    """

    blogsetting = get_blog_setting()

    return {
        'article': article,
        'isindex': isindex,
        'user': user,
        'open_site_comment': blogsetting.open_site_comment,
    }


# 返回用户头像URL
# 模板使用方法:  {{ email|gravatar_url:150 }}
@register.filter
def gravatar_url(email, size=40):
    """获得用户头像 - 优先使用OAuth头像，否则使用默认头像"""
    cachekey = 'avatar/' + email
    url = cache.get(cachekey)
    if url:
        return url

    # 检查OAuth用户是否有自定义头像
    usermodels = OAuthUser.objects.filter(email=email)
    if usermodels:
        # 过滤出有头像的用户
        users_with_picture = list(filter(lambda x: x.picture is not None, usermodels))
        if users_with_picture:
            # 获取默认头像路径用于比较
            default_avatar_path = static('picture/user.png')

            # 优先选择非默认头像的用户，否则选择第一个
            non_default_users = [u for u in users_with_picture if
                                 u.picture != default_avatar_path and not u.picture.endswith('/user.png')]
            selected_user = non_default_users[0] if non_default_users else users_with_picture[0]

            url = selected_user.picture
            cache.set(cachekey, url, 60 * 60 * 24)  # 缓存24小时

            avatar_type = 'non-default' if non_default_users else 'default'
            logger.info('Using {} OAuth avatar for {} from {}'.format(avatar_type, email, selected_user.type))
            return url

    # 使用默认头像
    url = static('picture/user.png')
    cache.set(cachekey, url, 60 * 60 * 24)  # 缓存24小时
    logger.info('Using default avatar for {}'.format(email))
    return url


@register.filter
def gravatar(email, size=40):
    """获得用户头像HTML标签"""
    url = gravatar_url(email, size)
    return mark_safe(
        '<img src="%s" height="%d" width="%d" class="avatar" alt="用户头像">' %
        (url, size, size))


@register.simple_tag
def query(qs, **kwargs):
    """查询集函数, 根据**kwargs的过滤条件过滤"""
    """ template tag which allows queryset filtering. Usage:
          {% query books author=author as mybooks %}
          {% for book in mybooks %}
            ...
          {% endfor %}
    """
    return qs.filter(**kwargs)


@register.filter
def addstr(arg1, arg2):
    """concatenate arg1 & arg2"""
    return str(arg1) + str(arg2)


# === 插件系统模板标签 ===
@register.simple_tag(takes_context=True)
def render_plugin_widgets(context, position, **kwargs):
    """
    渲染指定位置的所有插件组件
    Args:
        context: 模板上下文
        position: 位置标识
        **kwargs: 传递给插件的额外参数
    Returns:
        按优先级排序的所有插件HTML内容
    """
    from LGweb.plugin_manage.loader import get_loaded_plugins

    widgets = []

    # 遍历所有可用插件, 开始指定位置的插件渲染
    for plugin in get_loaded_plugins():
        # 尝试渲染指定部位的所用可用插件, 结果以字典的形式返回
        try:
            widget_data = plugin.render_position_widget(
                position=position,
                context=context,
                **kwargs
            )
            if widget_data:
                widgets.append(widget_data)

        except Exception as e:
            logger.error(f"Error rendering widget from plugin {plugin.PLUGIN_NAME}: {e}")

    # 按优先级排序（数字越小优先级越高）
    widgets.sort(key=lambda x: x['priority'])

    # 合并HTML内容
    html_parts = [widget['html'] for widget in widgets]

    return mark_safe(''.join(html_parts))


@register.simple_tag(takes_context=True)
def plugin_head_resources(context):
    """渲染所有插件的head资源（仅自定义HTML，CSS已集成到压缩系统）"""
    from LGweb.plugin_manage.loader import get_loaded_plugins

    resources = []

    for plugin in get_loaded_plugins():
        try:
            # 只处理自定义head HTML（CSS文件已通过压缩系统处理）
            head_html = plugin.get_head_html(context)
            if head_html:
                resources.append(head_html)

        except Exception as e:
            logger.error(f"Error loading head resources from plugin {plugin.PLUGIN_NAME}: {e}")

    return mark_safe('\n'.join(resources))


@register.simple_tag(takes_context=True)
def plugin_body_resources(context):
    """渲染所有插件的body资源（仅自定义HTML，JS已集成到压缩系统）"""
    from LGweb.plugin_manage.loader import get_loaded_plugins

    resources = []

    for plugin in get_loaded_plugins():
        try:
            # 只处理自定义body HTML（JS文件已通过压缩系统处理）
            body_html = plugin.get_body_html(context)
            if body_html:
                resources.append(body_html)

        except Exception as e:
            logger.error(f"Error loading body resources from plugin {plugin.PLUGIN_NAME}: {e}")

    return mark_safe('\n'.join(resources))


@register.inclusion_tag('plugins/css_includes.html')
def plugin_compressed_css():
    """插件CSS压缩包含模板"""
    from LGweb.plugin_manage.loader import get_loaded_plugins

    css_files = []
    for plugin in get_loaded_plugins():
        for css_file in plugin.get_css_files():
            css_url = plugin.get_static_url(css_file) # 拼接静态文件路径
            css_files.append(css_url)

    return {'css_files': css_files}


@register.inclusion_tag('plugins/js_includes.html')
def plugin_compressed_js():
    """插件JS压缩包含模板"""
    from LGweb.plugin_manage.loader import get_loaded_plugins

    js_files = []
    for plugin in get_loaded_plugins():
        for js_file in plugin.get_js_files():
            js_url = plugin.get_static_url(js_file)
            js_files.append(js_url)

    return {'js_files': js_files}


@register.simple_tag(takes_context=True)
def plugin_widget(context, plugin_name, widget_type='default', **kwargs):
    """
    渲染指定插件的组件

    使用方式：
    {% plugin_widget 'article_recommendation' 'bottom' article=article count=5 %}
    """
    from LGweb.plugin_manage.loader import get_plugin_by_slug

    plugin = get_plugin_by_slug(plugin_name)
    if plugin and hasattr(plugin, 'render_template'):
        try:
            widget_context = {**context.flatten(), **kwargs}
            template_name = f"{widget_type}.html"
            return mark_safe(plugin.render_template(template_name, widget_context))
        except Exception as e:
            logger.error(f"Error rendering plugin widget {plugin_name}.{widget_type}: {e}")

    return ""