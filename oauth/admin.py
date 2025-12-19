import logging

from django.contrib import admin
from django.urls import reverse
from django.utils.html import format_html
from .models import OAuthUser,OAuthConfig

logger = logging.getLogger(__name__)

class OAuthUserAdmin(admin.ModelAdmin):
    search_fields = ('nickname', 'email')
    list_per_page = 20
    list_display = (
        'id',
        'nickname',
        'link_to_usermodel', # 自定义方法
        'show_user_image',   # 自定义方法
        'type',
        'email',
    )
    list_display_links = ('id', 'nickname')
    list_filter = ('author', 'type',)
    readonly_fields = []

    # 动态指定哪些字段在编辑页面上显示为只读
    def get_readonly_fields(self, request, obj=None):
        return list(self.readonly_fields) + \
               [field.name for field in obj._meta.fields] + \
               [field.name for field in obj._meta.many_to_many]

    # 禁止添加新用户
    def has_add_permission(self, request):
        return False

    # 链接到关联用户
    def link_to_usermodel(self, obj):
        if obj.author:
            info = (obj.author._meta.app_label, obj.author._meta.model_name)
            link = reverse('admin:%s_%s_change' % info, args=(obj.author.id,))
            return format_html(
                u'<a href="%s">%s</a>' % (link, obj.author.nickname if obj.author.nickname else obj.author.email)
            )

    # 显示用户头像缩略图
    def show_user_image(self, obj):
        if obj.picture:
            return format_html('<img src="{}" style="width:50px;height:50px;">', obj.picture)
        return "无头像"

    link_to_usermodel.short_description = '对应用户'
    show_user_image.short_description = '用户头像'


class OAuthConfigAdmin(admin.ModelAdmin):
    list_display = ('type', 'appkey', 'appsecret', 'is_enable')
    list_filter = ('type',)

from LGweb.admin_site import admin_site
admin_site.register(OAuthUser, OAuthUserAdmin)
admin_site.register(OAuthConfig, OAuthConfigAdmin)