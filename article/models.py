import logging
import re
from abc import abstractmethod
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.urls import reverse
from django.utils.timezone import now
from mdeditor.fields import MDTextField
from uuslug import slugify

from LGweb.utils import cache_decorator, cache, get_current_site

logger = logging.getLogger(__name__)

# -----------------------
# 链接显示类型
# -----------------------
class LinkShowType(models.TextChoices):
    I = ('i', '首页显示')
    L = ('l', '列表页显示')
    P = ('p', '文章页显示')
    A = ('a', '全部显示')
    S = ('s', '幻灯片显示')


# -----------------------
# 抽象基类
# -----------------------
class BaseModel(models.Model):
    id = models.AutoField(primary_key=True)
    creation_time = models.DateTimeField('创建时间', default=now)
    last_modify_time = models.DateTimeField('最后更新时间', default=now)

    class Meta:
        abstract = True

    @abstractmethod
    def get_absolute_url(self):
        pass

    def save(self, *args, **kwargs):
        """
        模型保存钩子
        基类实现, 保存的时候统一生成slug
        """
        if isinstance(self, Article) and kwargs.get('update_fields') == ['views']:
            # 单独更新浏览次数时直接使用 update() 避免信号触发
            Article.objects.filter(pk=self.pk).update(views=self.views)
            return

        # 自动生成 slug
        if hasattr(self, 'slug'):
            source = getattr(self, 'title', None) or getattr(self, 'name', None)
            if source:
                self.slug = slugify(source)

        self.last_modify_time = now()
        super().save(*args, **kwargs)

    def get_full_url(self):
        """返回完整 URL"""
        site = get_current_site().domain
        return f"https://{site}{self.get_absolute_url()}"


# -----------------------
# 文章模型
# -----------------------
_MARKDOWN_IMG_RE = re.compile(r'!\[.*?\]\((https?://[^\s)]+)\)', re.DOTALL)

class Article(BaseModel):

    STATUS_CHOICES = (('d', '草稿'), ('p', '已发布'))
    COMMENT_STATUS = (('o', '打开'), ('c', '关闭'))
    TYPE = (('a', '普通文章'), ('p', '页面'))

    title = models.CharField('标题', max_length=200, unique=True)
    body = MDTextField('文章内容')
    pub_time = models.DateTimeField('发布时间', default=now)
    status = models.CharField('当前状态', max_length=1, choices=STATUS_CHOICES, default='d')
    comment_status = models.CharField('评论权限', max_length=1, choices=COMMENT_STATUS, default='o')
    type = models.CharField('类型', max_length=1, choices=TYPE, default='a')
    views = models.PositiveIntegerField('浏览次数', default=1)
    author = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name='作者', on_delete=models.CASCADE)
    article_order = models.IntegerField('排序权重', default=0) # 大于0会被置顶
    show_toc = models.BooleanField('是否显示目录', default=False)
    category = models.ForeignKey('Category', verbose_name='所属分类', on_delete=models.CASCADE)
    tags = models.ManyToManyField('Tag', verbose_name='标签', blank=True)

    class Meta:
        ordering = ['-article_order', '-pub_time']
        verbose_name = '文章'
        verbose_name_plural = verbose_name
        get_latest_by = 'id'

    def __str__(self):
        return self.title

    def body_to_string(self):
        return self.body

    def get_absolute_url(self):
        """返回文章文章详情页的 URL """
        return reverse('article:detailbyid', kwargs={
            'article_id': self.id,
            'year': self.creation_time.year,
            'month': self.creation_time.month,
            'day': self.creation_time.day
        })

    @cache_decorator(60 * 60 * 10)
    def get_category_tree(self):
        """返回含有(类名, url)全分类的列表"""
        tree = self.category.get_category_tree()

        return [(c.name, c.get_absolute_url()) for c in tree]

    def viewed(self):
        """增加浏览次数"""
        self.views += 1
        self.save(update_fields=['views'])

    def comment_list(self):
        """缓存评论"""
        cache_key = f'article_comments_{self.id}'
        comments = cache.get(cache_key)
        if comments is None:
            comments = self.comment_set.filter(is_enable=True).order_by('-id')
            cache.set(cache_key, comments, 60 * 100)
            logger.debug(f"Set comments cache for article {self.id}")
        return comments

    def get_admin_url(self):
        """后台编辑链接"""
        return reverse(f'admin:{self._meta.app_label}_{self._meta.model_name}_change', args=(self.pk,))

    @cache_decorator(expiration=60 * 100)
    def next_article(self):
        return Article.objects.filter(id__gt=self.id, status='p').order_by('id').first()

    @cache_decorator(expiration=60 * 100)
    def prev_article(self):
        return Article.objects.filter(id__lt=self.id, status='p').order_by('-id').first()

    def get_first_image_url(self):
        """提取Markdown中的第一张图片URL"""
        match = _MARKDOWN_IMG_RE.search(self.body)
        return match.group(1) if match else ""


# -----------------------
# 分类模型
# -----------------------
class Category(BaseModel):
    name = models.CharField('类名', max_length=30, unique=True)
    parent_category = models.ForeignKey('self', verbose_name='父级分类', blank=True, null=True, on_delete=models.CASCADE)
    slug = models.SlugField(max_length=60, blank=True, default='no-slug')
    index = models.IntegerField(default=0, verbose_name='顺序权重')

    class Meta:
        ordering = ['-index']
        verbose_name = '分类'
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        # 返回分类详情页面url
        return reverse('article:category_detail', kwargs={'category_name': self.slug})

    @cache_decorator(60 * 60 * 10)
    def get_category_tree(self):
        """从当前节点开始, 递归获得当前分类和所有父级分类"""
        tree = []
        node = self
        while node:
            tree.append(node)
            node = node.parent_category
        return tree

    @cache_decorator(60 * 60 * 10)
    def get_sub_categorys(self):
        """递归获得所有子分类"""
        categories = []
        def collect(category):
            children = Category.objects.filter(parent_category=category)
            for child in children:
                if child not in categories:
                    categories.append(child)
                    collect(child)
        collect(self)
        return categories


# -----------------------
# 标签模型
# -----------------------
class Tag(BaseModel):
    name = models.CharField('标签名', max_length=30, unique=True)
    slug = models.SlugField(max_length=60, blank=True, default='no-slug')

    class Meta:
        ordering = ['name']
        verbose_name = '标签'
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse('article:tag_detail', kwargs={'tag_name': self.slug})

    @cache_decorator(60)
    def get_article_count(self):
        """计算文章数量"""
        return Article.objects.filter(tags__name=self.name, status='p').distinct().count()


# -----------------------
# 友情链接
# -----------------------
class Links(models.Model):
    name = models.CharField('友链名称', max_length=30, unique=True)
    link = models.URLField('链接')
    sequence = models.IntegerField('顺序权重', unique=True)
    is_enable = models.BooleanField('是否显示', default=True)
    show_type = models.CharField('显示位置', max_length=1, choices=LinkShowType.choices, default=LinkShowType.I)
    creation_time = models.DateTimeField('创建时间', default=now)
    last_mod_time = models.DateTimeField('修改时间', default=now)

    class Meta:
        ordering = ['-sequence']
        verbose_name = '友情链接'
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.name


# -----------------------
# 侧边栏
# -----------------------
class SideBar(models.Model):
    name = models.CharField('标题', max_length=100)
    content = models.TextField('内容')
    sequence = models.IntegerField('顺序权重', unique=True)
    is_enable = models.BooleanField('是否启用', default=True)
    creation_time = models.DateTimeField('创建时间', default=now)
    last_mod_time = models.DateTimeField('修改时间', default=now)

    class Meta:
        ordering = ['sequence']
        verbose_name = '侧边栏内容'
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.name


# -----------------------
# 网站配置
# -----------------------
class BlogSettings(models.Model):
    site_name = models.CharField('网站名称', max_length=200, default='')
    site_description = models.TextField('网站描述', max_length=1000, default='')
    site_seo_description = models.TextField('SEO 描述', max_length=1000, default='')
    site_keywords = models.TextField('SEO 关键词', max_length=1000, default='')
    article_sub_length = models.IntegerField('文章摘要长度', default=200)
    sidebar_article_count = models.IntegerField('侧边栏文章数量', default=5)
    sidebar_comment_count = models.IntegerField('侧边栏评论数量', default=5)
    article_comment_count = models.IntegerField('文章评论数量', default=5)
    show_google_adsense = models.BooleanField('是否显示广告', default=False)
    google_adsense_codes = models.TextField('广告代码', max_length=2000, blank=True, default='')
    open_site_comment = models.BooleanField('开启全站评论', default=True)
    global_header = models.TextField('公共头部', blank=True, default='')
    global_footer = models.TextField('公共尾部', blank=True, default='')
    beian_code = models.CharField('备案号', max_length=2000, blank=True, default='')
    analytics_code = models.TextField('网站统计代码', max_length=1000, default='')
    show_gongan_code = models.BooleanField('是否显示公安备案号', default=False)
    gongan_beiancode = models.TextField('公安备案号', max_length=2000, blank=True, default='')
    comment_need_review = models.BooleanField('评论是否需要审核', default=False)

    class Meta:
        verbose_name = '网站配置'
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.site_name or "网站配置"

    def clean(self):
        """限制只能有一个实例"""
        if BlogSettings.objects.exclude(id=self.id).exists():
            raise ValidationError('只能有一个网站配置实例')

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        cache.clear()
        logger.info("博客配置更新，缓存已清空")
