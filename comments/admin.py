from django.contrib import admin
from django.urls import reverse
from django.utils.html import format_html
from .models import Comment
from LGweb.admin_site import webUserAdmin_site,userBaseModelAdmin


def disable_commentstatus(modeladmin, request, queryset):
    queryset.update(is_enable=False)


def enable_commentstatus(modeladmin, request, queryset):
    for obj in queryset:
        obj.is_enable = True
        obj.save()


disable_commentstatus.short_description = ('隐藏评论')
enable_commentstatus.short_description = ('展示评论')

class CommentAdmin(admin.ModelAdmin):
    list_per_page = 20
    list_display = (
        'id',
        'body',
        'link_to_userinfo',
        'link_to_article',
        'is_enable',
        'creation_time'
    )
    list_display_links = ('id', 'body', 'is_enable')
    search_fields = (
        'body',
        'author__username',
        'author__email',
        'article__title',
    )

    list_filter = ('is_enable',)

    exclude = ('creation_time', 'last_modify_time')
    actions = [disable_commentstatus, enable_commentstatus]
    raw_id_fields = ('author', 'article')

    def link_to_userinfo(self, obj):
        user = obj.author
        # 安全获取 nickname，若无则回退到 username 或 email
        nickname = getattr(user, 'nickname', None) or user.get_full_name() or user.username or user.email
        info = (user._meta.app_label, user._meta.model_name)
        link = reverse('admin:%s_%s_change' % info, args=(user.pk,))
        return format_html('<a href="{}">{}</a>', link, nickname)

    def link_to_article(self, obj):
        info = (obj.article._meta.app_label, obj.article._meta.model_name)
        link = reverse('admin:%s_%s_change' % info, args=(obj.article.id,))
        return format_html(
            u'<a href="%s">%s</a>' % (link, obj.article.title))

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser  # 仅超级用户可删

    link_to_userinfo.short_description = ('作者')
    link_to_article.short_description = ('出处')

@admin.register(Comment,site=webUserAdmin_site)
class userCommentAdmin(userBaseModelAdmin):
    user_field = 'author'

    list_display = 'body','is_enable','creation_time'

    def has_add_permission(self, request):
        return False

from LGweb.admin_site import admin_site
admin_site.register(Comment, CommentAdmin)