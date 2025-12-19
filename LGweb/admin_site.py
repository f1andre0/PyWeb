from django.contrib.admin import AdminSite
from django.contrib.sites.admin import SiteAdmin
from django.contrib.sites.models import Site
from django.contrib import admin

# 自定义独立后台站点
class WebAdminSite(AdminSite):

    site_header = 'AI职造师'
    site_title = 'admin'
    index_title = '站点管理'

    def __init__(self, name='admin'):
        super().__init__(name)

    def has_permission(self, request):
        return request.user.is_superuser

admin_site = WebAdminSite(name='admin')

class WebUserAdminSite(AdminSite):

    site_header = 'AI职造师'
    site_title = 'admin'
    index_title = '站点管理'

    def __init__(self, name='webUserAdmin'):
        super().__init__(name)

    def has_permission(self, request):
        return request.user.is_active

webUserAdmin_site = WebUserAdminSite(name='webUserAdmin')


class userBaseModelAdmin(admin.ModelAdmin):
    """
    这是一个基类，实现了：
    1. 列表页只显示属于当前用户的数据。
    2. 保存时自动将 owner 字段设为当前用户。
    3. 自动赋予增删改查权限(因为普通用户默认没有Django权限)。
    """
    # 子类需要定义这个变量，告诉基类哪个字段代表“作者”
    # 例如文章模型是 'author'，评论模型是 'user'
    user_field = 'author'

    def get_queryset(self, request):
        """关键：只查询当前用户的数据"""
        qs = super().get_queryset(request)
        return qs.filter(**{self.user_field: request.user})

    def save_model(self, request, obj, form, change):
        """关键：保存时强制设置作者为当前用户"""
        if not change:  # 如果是新增
            setattr(obj, self.user_field, request.user)
        super().save_model(request, obj, form, change)

    def get_exclude(self, request, obj=None):
        """关键：在表单中隐藏作者字段，防止用户篡改"""
        excluded = super().get_exclude(request, obj) or []
        return list(excluded) + [self.user_field]

    # --- 权限控制部分 ---
    # 普通用户默认没有 django_content_type 表里的权限
    # 我们在这里直接返回 True，允许他们操作自己的后台

    def has_module_permission(self, request):
        return True

    def has_view_permission(self, request, obj=None):
        return True

    def has_add_permission(self, request):
        return True

    def has_change_permission(self, request, obj=None):
        # 如果有对象(obj)，再检查一下这个对象是不是真的是他的 (双重保险)
        if obj and getattr(obj, self.user_field) != request.user:
            return False
        return True

    def has_delete_permission(self, request, obj=None):
        if obj and getattr(obj, self.user_field) != request.user:
            return False
        return True


admin_site.register(Site, SiteAdmin)