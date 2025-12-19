from django.contrib import admin
from django.utils.html import escape
from django.utils.safestring import mark_safe
from django.contrib.admin.models import DELETION,LogEntry
from django.urls import reverse, NoReverseMatch
from django.contrib.contenttypes.models import ContentType
from django.utils.encoding import force_str

LogEntry._meta.verbose_name = "操作日志"
LogEntry._meta.verbose_name_plural = "操作日志"

class LogEntryAdmin(admin.ModelAdmin):
    list_filter = [
        'content_type'
    ]

    search_fields = [
        'object_repr',
        'change_message'
    ]

    list_display_links = [
        'action_time',
        'get_change_message',
    ]
    list_display = [
        'action_time',
        'user_link',
        'content_type',
        'object_link',
        'get_change_message',
    ]

    # 权限管理
    def has_add_permission(self, request):
        """
        禁止添加日志
        """
        return False

    def has_change_permission(self, request, obj=None):
        """
        仅超级用户或有权限的用户能查看，且禁止修改
        """
        return (
                request.user.is_superuser or
                request.user.has_perm('admin.change_logentry')
        ) and request.method != 'POST'

    def has_delete_permission(self, request, obj=None):
        """
        禁止删除
        """
        return False

    def object_link(self, obj):
        """
        为被操作用户生成连接跳转
        """
        object_link = escape(obj.object_repr)
        content_type = obj.content_type

        if obj.action_flag != DELETION and content_type is not None:
            # try returning an actual link instead of object repr string
            try:
                url = reverse(
                    'admin:{}_{}_change'.format(content_type.app_label,
                                                content_type.model),
                    args=[obj.object_id]
                )
                object_link = '<a href="{}">{}</a>'.format(url, object_link)
            except NoReverseMatch:
                pass
        return mark_safe(object_link)

    def user_link(self, obj):
        content_type = ContentType.objects.get_for_model(type(obj.user))
        user_link = escape(force_str(obj.user))
        try:
            url = reverse(
                'admin:{}_{}_change'.format(content_type.app_label, content_type.model),
                args=[obj.user.pk]
            )
            user_link = '<a href="{}">{}</a>'.format(url, user_link)
        except NoReverseMatch:
            pass
        return mark_safe(user_link)

    user_link.admin_order_field = 'user'

    def get_queryset(self, request):
        queryset = super(LogEntryAdmin, self).get_queryset(request)
        return queryset.prefetch_related('content_type')

    def get_actions(self, request):
        actions = super(LogEntryAdmin, self).get_actions(request)
        if 'delete_selected' in actions:
            del actions['delete_selected']
        return actions

    def get_change_message(self, obj):
        return obj.get_change_message()

    get_change_message.short_description = "变更详情"

from LGweb.admin_site import admin_site
admin_site.register(LogEntry, LogEntryAdmin)