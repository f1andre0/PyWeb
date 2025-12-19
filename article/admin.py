from django import forms
from django.contrib import admin
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils.html import format_html

# Register your models here.
from .models import Article, Category, Tag, Links, SideBar, BlogSettings
from LGweb.admin_site import userBaseModelAdmin, admin_site, webUserAdmin_site


class ArticleForm(forms.ModelForm):

    class Meta:
        model = Article
        fields = '__all__'


def makr_article_publish(modeladmin, request, queryset):
    """批量将选中的文章状态更新为“已发布（publish）"""
    queryset.update(status='p')


def draft_article(modeladmin, request, queryset):
    """批量将文章改为“草稿（draft）”"""
    queryset.update(status='d')


def close_article_commentstatus(modeladmin, request, queryset):
    """批量关闭评论功能。"""
    queryset.update(comment_status='c')


def open_article_commentstatus(modeladmin, request, queryset):
    """批量打开评论功能。"""
    queryset.update(comment_status='o')


makr_article_publish.short_description = ('发布选中文章')
draft_article.short_description = ('将选中文章设为草稿')
close_article_commentstatus.short_description = ('关闭评论')
open_article_commentstatus.short_description = ('开启评论')


class ArticlelAdmin(admin.ModelAdmin):
    class Media:
        css = {
            'all': ('/static/css/article/admin_fix.css',)
        }

    list_per_page = 20
    search_fields = ('body', 'title')
    form = ArticleForm
    # 列表页
    list_display = (
        'id',
        'title',
        'author',
        'link_to_category',
        'creation_time',
        'views',
        'status',
        'type',
        'article_order'
    )
    list_display_links = ('id', 'title')
    list_filter = ('status', 'type', 'category')
    date_hierarchy = 'creation_time'
    filter_horizontal = ('tags',)
    exclude = ('creation_time', 'last_modify_time')
    view_on_site = True
    actions = [
        makr_article_publish,
        draft_article,
        close_article_commentstatus,
        open_article_commentstatus
    ]

    raw_id_fields = ('author', 'category',)

    def link_to_category(self, obj):
        """让后台“文章列表”中分类列能直接跳转到该分类的编辑页"""
        info = (obj.category._meta.app_label, obj.category._meta.model_name)
        link = reverse('admin:%s_%s_change' % info, args=(obj.category.id,))
        return format_html(u'<a href="%s">%s</a>' % (link, obj.category.name))

    link_to_category.short_description = ('分类')

    # def get_form(self, request, obj=None, **kwargs):
    #     """后台选择作者时，只能选超级用户"""
    #     form = super(ArticlelAdmin, self).get_form(request, obj, **kwargs)
    #     form.base_fields['author'].queryset = get_user_model().objects.filter(is_superuser=True)
    #     return form

    def save_model(self, request, obj, form, change):
        super(ArticlelAdmin, self).save_model(request, obj, form, change)

    def get_view_on_site_url(self, obj=None):
        """当点击“查看站点中该对象”按钮时，跳转到文章在前台的完整 URL。"""
        if obj:
            url = obj.get_full_url()
            return url
        else:
            from LGweb.utils import get_current_site
            site = get_current_site().domain
            return site

class TagAdmin(admin.ModelAdmin):
    exclude = ('slug', 'last_modify_time', 'creation_time')

class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'parent_category', 'index')
    exclude = ('slug', 'last_modify_time', 'creation_time')
    search_fields = ('name',)

class LinksAdmin(admin.ModelAdmin):
    exclude = ('last_mod_time', 'creation_time')

class SideBarAdmin(admin.ModelAdmin):
    list_display = ('name', 'content', 'is_enable', 'sequence')
    exclude = ('last_mod_time', 'creation_time')

class BlogSettingsAdmin(admin.ModelAdmin):
    pass

@admin.register(Article, site=webUserAdmin_site)
class userArticleAdmin(userBaseModelAdmin):
    class Media:
        css = {
            'all': ('/static/css/article/admin_fix.css',)
        }
    user_field = 'author'

    list_display = (
        'id',
        'title',
        'category',
        'status',
        'views',
        'creation_time',
    )

    # 详情页
    list_per_page = 20
    list_max_show_all = 200
    search_fields = 'title','category__name',
    list_display_links = ('id', 'title')
    list_filter = ('status', 'category')
    date_hierarchy = 'creation_time'
    empty_value_display = 'N/A'

    # 编辑页
    fieldsets = (
        ('基本信息',{
            'fields': ('title', 'body','category','tags'),

        }),
        ('状态设置',{
            'classes': ('collapse',),
            'fields': ('show_toc',),
        }),
    )

    filter_horizontal = ('tags',)

@admin.register(Category, site=webUserAdmin_site)
class userCategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'parent_category', 'index')
    exclude = ('slug', 'last_modify_time', 'creation_time')
    search_fields = ('name',)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False



admin_site.register(Article, ArticlelAdmin)
admin_site.register(Category, CategoryAdmin)
admin_site.register(Tag, TagAdmin)
admin_site.register(Links, LinksAdmin)
admin_site.register(SideBar, SideBarAdmin)
admin_site.register(BlogSettings, BlogSettingsAdmin)
