from django.contrib.sites.models import Site
from django.core.cache import cache
from hashlib import sha256

import random
import string
import logging
import markdown
import bleach
import uuid
import requests
from django.conf import settings
from django.core.files.storage import default_storage
from django.core.files.base import ContentFile
from PIL import Image
from io import BytesIO

import re
from pygments import highlight
from pygments.lexers import get_lexer_by_name, guess_lexer
from pygments.formatters import HtmlFormatter

PYGMENTS_THEME = 'friendly'        # 浅色清晰主题（你现在最爱的）

_formatter = HtmlFormatter(
    style=PYGMENTS_THEME,
    cssclass="highlight",
    linenos='inline',           # 开启行号
    linenostart=1,
    noclasses=False,  # 表示使用css类进行高亮
)

logger = logging.getLogger(__name__)

def cache_decorator(expiration=3 * 60):
    def wrapper(func):
        def news(*args, **kwargs):
            try:
                view = args[0]
                key = view.get_cache_key()
            except:
                key = None
            if not key:
                unique_str = repr((func, args, kwargs))

                m = sha256(unique_str.encode('utf-8'))
                key = m.hexdigest()
            value = cache.get(key)
            if value is not None:
                # logger.info('cache_decorator get cache:%s key:%s' % (func.__name__, key))
                if str(value) == '__default_cache_value__':
                    return None
                else:
                    return value
            else:
                logger.debug(
                    'cache_decorator set cache:%s key:%s' %
                    (func.__name__, key))
                value = func(*args, **kwargs)
                if value is None:
                    cache.set(key, '__default_cache_value__', expiration)
                else:
                    cache.set(key, value, expiration)
                return value

        return news

    return wrapper

@cache_decorator()
def get_current_site():
    site = Site.objects.get_current()
    return site

def is_remote_url(url):
    """判断 URL 是否为远程资源"""
    return url.startswith('http://') or url.startswith('https://')

def send_email(emailto, title, content):
    # 用时导入
    from LGweb.signals import send_email_signal
    send_email_signal.send(
        sender=send_email,
        emailto=emailto,
        title=title,
        content=content
    )

def get_sha256(str):
    m = sha256(str.encode('utf-8'))
    return m.hexdigest()

def generate_code():
    return ''.join(random.sample(string.digits, 6))

def delete_view_cache(prefix, keys):
    from django.core.cache.utils import make_template_fragment_key
    key = make_template_fragment_key(prefix, keys)
    cache.delete(key)

def save_user_avatar(url):
    """
    安全下载并保存用户头像到 MEDIA_ROOT，返回可访问的 URL 路径
    已经是本地路径则直接返回
    """
    # 如果不是远程 URL，则认为已经是本地文件
    if not is_remote_url(url):
        return url

    try:
        logger.info(f"Downloading avatar from: {url}")
        rsp = requests.get(url, timeout=5)
        rsp.raise_for_status()

        # 验证 Content-Type
        content_type = rsp.headers.get('content-type', '').lower()
        if not content_type.startswith('image/'):
            logger.warning(f"Invalid content-type: {content_type}")
            return None

        # 读取内容
        image_content = BytesIO(rsp.content)

        # 验证图片有效性
        try:
            img = Image.open(image_content)
            img.verify()
            image_content.seek(0)
        except Exception as e:
            logger.error(f"Invalid image content: {e}")
            return None

        # 确定扩展名
        ext = '.jpg'
        if content_type == 'image/png':
            ext = '.png'
        elif content_type == 'image/gif':
            ext = '.gif'

        # 生成唯一文件名
        filename = f"avatar/{uuid.uuid4().hex}{ext}"

        # 保存到 MEDIA_ROOT
        saved_path = default_storage.save(filename, ContentFile(image_content.getvalue()))

        return f"{settings.MEDIA_URL}{saved_path}"

    except Exception as e:
        logger.error(f"Failed to save avatar from {url}: {e}", exc_info=True)
        return None

# 网站配置获取
def get_blog_setting():
    value = cache.get('get_blog_setting')
    if value:
        return value
    else:
        from article.models import BlogSettings
        if not BlogSettings.objects.count():
            setting = BlogSettings()
            setting.site_name = 'AI职造师'
            setting.site_description = '基于Django的可视化招聘分析网站'
            setting.site_seo_description = '基于Django的可视化招聘分析网站'
            setting.site_keywords = 'Django,Python'
            setting.article_sub_length = 300
            setting.sidebar_article_count = 10
            setting.sidebar_comment_count = 5
            setting.show_google_adsense = False
            setting.open_site_comment = True
            setting.analytics_code = ''
            setting.beian_code = ''
            setting.show_gongan_code = False
            setting.comment_need_review = True
            setting.save()
        value = BlogSettings.objects.first()
        logger.info('set cache get_blog_setting')
        cache.set('get_blog_setting', value)
        return value


class CommonMarkdown:
    """用于封装 Markdown 转换相关的工具函数"""
    @staticmethod
    def _convert_markdown(value):
        """创建复用的markdown对象 ,方便后续处理文本"""
        md = markdown.Markdown(
            extensions=[
                'extra',
                'toc',
                'tables'
            ]
        )
        raw_body = md.convert(value)
        toc = md.toc

        # 定义pygments代码块高亮替换逻辑
        def pygments_replace(match):
            lang = (match.group(1) or "text").strip()  # 代码块声明的语言
            code = match.group(2) # 代码文本本体
            # 语法解析器
            try:
                lexer = get_lexer_by_name(lang, stripall=True) if lang else guess_lexer(code)
            except:
                lexer = guess_lexer(code)

            return highlight(code, lexer, _formatter)

        # 全局替换代码块为高亮 HTML
        body = re.sub(
            r'<pre><code(?:\s+class="language-([^"]*)")?>(.*?)</code></pre>',
            pygments_replace,
            raw_body,
            flags=re.DOTALL
        )

        return body, toc

    @staticmethod
    def get_markdown_with_toc(value):
        body, toc = CommonMarkdown._convert_markdown(value)
        return body, toc

    @staticmethod
    def get_markdown(value):
        body, toc = CommonMarkdown._convert_markdown(value)
        return body

ALLOWED_TAGS = ['a', 'abbr', 'acronym', 'b', 'blockquote', 'code', 'em', 'i', 'li', 'ol', 'pre', 'strong', 'ul',
                'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'p', 'span', 'div', 'img', 'table', 'thead', 'tbody', 'tr', 'th', 'td']

# 安全的class值白名单 - 只允许代码高亮相关的class
ALLOWED_CLASSES = [
    'highlight', 'hll', 'c', 'err', 'k', 'l', 'n', 'o', 'p', 'ch', 'cm', 'cp', 'c1', 'cs',
    'gd', 'ge', 'gr', 'gh', 'gi', 'go', 'gp', 'gs', 'gu', 'gt', 'kc', 'kd', 'kn', 'kp', 'kr',
    'kt', 'm', 's', 'na', 'nb', 'nc', 'no', 'nd', 'ni', 'ne', 'nf', 'nl', 'nn', 'nt', 'nv',
    'ow', 'w', 'mb', 'mf', 'mh', 'mi', 'mo', 'sa', 'sb', 'sc', 'dl', 'sd', 's2', 'se', 'sh',
    'si', 'sx', 'sr', 's1', 'ss', 'bp', 'fm', 'vc', 'vg', 'vi', 'vm', 'il'
]

def class_filter(tag, name, value):
    """自定义class属性过滤器"""
    if name == 'class':
        # 只允许预定义的安全class值
        allowed_classes = [cls for cls in value.split() if cls in ALLOWED_CLASSES]
        return ' '.join(allowed_classes) if allowed_classes else False
    return value

ALLOWED_ATTRIBUTES = {
    'a': ['href', 'title'],
    'abbr': ['title'],
    'acronym': ['title'],
    'img': ['src', 'alt', 'title'],
    '*': class_filter, # 所有标签都支持安全的 class
}

ALLOWED_PROTOCOLS = ['http', 'https', 'mailto']

def sanitize_html(html):
    """
    安全的HTML清理函数
    使用bleach库进行白名单过滤，防止XSS攻击
    """
    return bleach.clean(
        html,
        tags=ALLOWED_TAGS,
        attributes=ALLOWED_ATTRIBUTES,
        protocols=ALLOWED_PROTOCOLS,  # 限制允许的协议
        strip=True,  # 直接删除不允许的标签而不是转义
        strip_comments=True  # 移除HTML注释
    )