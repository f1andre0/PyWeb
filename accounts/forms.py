from django.contrib.auth import get_user_model, password_validation # 用于获取用户模型和密码验证
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm # Django 内置的登录和注册表单

from . import utils
from .models import WebUser


class LoginForm(AuthenticationForm):
    pass

from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.core.exceptions import ValidationError
from django.contrib.auth import get_user_model

class RegisterForm(UserCreationForm):

    username = forms.CharField(
        error_messages={
            'required': '用户名不能为空。',
            'unique': '该用户名已被使用。',
            'invalid': '用户名包含无效字符。',
        }
    )

    email = forms.EmailField(
        error_messages={
            'required': '邮箱不能为空。',
            'invalid': '请输入有效的邮箱地址。',
        }
    )

    password1 = forms.CharField(
        min_length=8,  # 密码最小长度
        error_messages={
            'required': '密码不能为空。',
            'min_length': '密码长度不能少于8位。',
        }
    )

    password2 = forms.CharField(
        error_messages={
            'required': '请再次输入密码。',
        }
    )

    def clean_username(self):
        username = self.cleaned_data.get("username")
        if username and get_user_model().objects.filter(username=username).exists():
            raise ValidationError("该用户名已被使用。")
        return username

    def clean_email(self):
        email = self.cleaned_data.get('email')
        if email and get_user_model().objects.filter(email=email).exists():
            raise ValidationError("该邮箱已被注册。")
        return email

    def clean_password1(self):
        password1 = self.cleaned_data.get("password1")
        if not password1:
            raise ValidationError("密码不能为空。")
        if len(password1) < 8:
            raise ValidationError("密码长度不能少于8位。")
        return password1

    def clean_password2(self):
        password1 = self.cleaned_data.get("password1")
        password2 = self.cleaned_data.get("password2")
        if not password2:
            raise ValidationError("请再次输入密码。")
        if password1 and password1 != password2:
            raise ValidationError("两次输入的密码不一致。")
        return password2

    class Meta:
        model = get_user_model()
        fields = ("username", "email", "password1", "password2")
        error_messages = {
            'username': {
                'unique': '该用户名已被使用。',
            },
            'email': {
                'invalid': '请输入有效的邮箱地址。',
            },
        }

class ForgetPasswordForm(forms.Form):
    """
    忘记密码表单
    用户输入邮箱、新密码、确认密码和验证码
    """
    email = forms.EmailField(
        error_messages={
            'required': '邮箱不能为空。',
            'invalid': '请输入有效的邮箱地址。',
        }
    )

    new_password1 = forms.CharField(
        min_length=8,
        error_messages={
            'required': '密码不能为空。',
            'min_length': '密码长度不能少于8位。',
        }
    )

    new_password2 = forms.CharField(
        error_messages={
            'required': '请再次输入密码。',
        }
    )

    code = forms.CharField(
        error_messages={
            'required': '验证码不能为空。',
        }
    )

    def clean_email(self):
        email = self.cleaned_data.get('email')
        user_model = get_user_model()
        try:
            self.user = user_model.objects.get(email=email)
        except user_model.DoesNotExist:
            raise ValidationError("该邮箱未注册。")
        return email

    def clean_new_password1(self):
        password1 = self.cleaned_data.get("new_password1")

        if not password1:
            raise ValidationError("密码不能为空。")
        if len(password1) < 8:
            raise ValidationError("密码长度不能少于8位。")
        if password1.isdigit():
            raise ValidationError("密码不能全为数字。")
        if password1.isalpha():
            raise ValidationError("密码不能全为字母。")
        return password1

    def clean_new_password2(self):
        password1 = self.cleaned_data.get("new_password1")
        password2 = self.cleaned_data.get("new_password2")
        if not password2:
            raise ValidationError("请再次输入密码。")
        if password1 and password1 != password2:
            raise ValidationError("两次输入的密码不一致。")
        return password2

    def clean_code(self):
        email = self.cleaned_data.get("email")
        code = self.cleaned_data.get("code")
        if email and code:
            error = utils.verify(email=email, code=code)
            if error:
                raise ValidationError(error)
        return code


class ForgetPasswordCodeForm(forms.Form):
    """
    忘记密码 - 请求发送验证码表单。
    用户只需提供注册邮箱。
    """
    email = forms.EmailField(
        label='Email'
        # EmailField 默认提供基本的邮箱格式校验
    )

    # 建议添加此方法以验证邮箱是否存在于系统中
    def clean_email(self):
        """可选：验证邮箱是否已注册"""
        email = self.cleaned_data.get('email')
        if not WebUser.objects.filter(email=email).exists():
            # 可根据安全策略决定是抛出错误还是静默处理
            # 抛出错误示例：
            # raise ValidationError("No account found with this email address."))
            # 静默处理示例（不推荐直接忽略，应在 view 中判断）：
            # self.email_exists = False # 可以设置一个标志位供 view 使用
            # 或者在 view 中单独查询
            pass # 此处暂不做处理，留待 view 处理
        # else:
        #     self.email_exists = True
        return email



