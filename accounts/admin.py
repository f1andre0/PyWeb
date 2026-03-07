from django import forms
from django.contrib.auth.admin import UserAdmin
from django.contrib import admin
from django.contrib.auth.forms import UserChangeForm
from django.contrib.auth.forms import UsernameField

from .models import WebUser,StudentProfile,TeacherProfile

class UserCreationForm(forms.ModelForm):
    """
    重写用户创建表单
    只验证了密码一致性 , 尚未处理长度 , 强度等检验
    """
    password1 = forms.CharField(label='password', widget=forms.PasswordInput)
    password2 = forms.CharField(label='Enter password again', widget=forms.PasswordInput)

    class Meta:
        model = WebUser
        fields = ('email',)

    def clean_password2(self):
        # Check that the two password entries match
        password1 = self.cleaned_data.get("password1")
        password2 = self.cleaned_data.get("password2")
        if password1 and password2 and password1 != password2:
            raise forms.ValidationError("passwords do not match")
        return password2

    def save(self, commit=True):
        """
        在保存新创建的用户时，先加密密码，再给用户设置来源字段，然后保存到数据库
        """
        user = super().save(commit=False)
        user.set_password(self.cleaned_data["password1"])
        if commit:
            user.source = 'adminsite'
            user.save()
        return user

class WebUserChangeForm(UserChangeForm):
    class Meta:
        model = WebUser
        fields = '__all__'
        field_classes = {'username': UsernameField}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

   # 拓展表内联
class StudentProfileInline(admin.StackedInline):
    model = StudentProfile
    can_delete = False
    verbose_name = '学生详细档案'
    verbose_name_plural = '学生详细档案'

class TeacherProfileInline(admin.StackedInline):
    model = TeacherProfile
    can_delete = False
    verbose_name = '教师详细档案'
    verbose_name_plural = '教师详细档案'

class WebUserAdmin(UserAdmin):
    form = WebUserChangeForm
    add_form = UserCreationForm
    list_display = (
        'id',
        'role',
        'nickname',
        'username',
        'email',
        'last_login',
        'date_joined',
        'source'
    )
    list_display_links = ('id', 'username')

    list_filter = ('role', 'is_staff', 'is_superuser', 'is_active')

    ordering = ('-id',)
    search_fields = ('username', 'nickname', 'email')

    fieldsets = (
        (None, {'fields': ('username', 'password')}),
        ('Personal info', {'fields': ('nickname', 'email','role')}),
        ('Permissions', {
            'fields': ('is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions'),
        }),
        ('Important dates', {'fields': ('last_login', 'date_joined')}),
        ('Source', {'fields': ('source',)}),
    )

    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('username', 'email', 'password1', 'password2'),
        }),
    )

    def get_inlines(self, request, obj=None):
        if not obj:
            return []
        if obj.role == WebUser.ROLE_STUDENT:
            return [StudentProfileInline]
        elif obj.role == WebUser.ROLE_TEACHER:
            return [TeacherProfileInline]
        return []


from LGweb.admin_site import admin_site

@admin.register(StudentProfile, site=admin_site)
class StudentProfileAdmin(admin.ModelAdmin):
    # 将 class_name 替换为 college 和 major
    list_display = ('user', 'student_id', 'college', 'major', 'enrollment_year')
    search_fields = ('user__username', 'student_id', 'college', 'major')
    list_filter = ('college', 'major', 'enrollment_year')

@admin.register(TeacherProfile, site=admin_site)
class TeacherProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'employee_id', 'department')
    search_fields = ('user__username', 'employee_id')

admin_site.register(WebUser, WebUserAdmin)
