from datetime import timedelta
from django.core.cache import cache
from django.core.exceptions import ValidationError

from LGweb.utils import send_email

# time_to_live
_code_ttl = timedelta(minutes=5)


def send_verify_email(to_mail: str, code: str, subject: str = ("Verify Email")):
    """发送重设密码验证码
    Args:
        to_mail: 接受邮箱
        subject: 邮件主题
        code: 验证码
    """
    html_content = (
        "你正在重置你的密码, 您的验证码为：%(code)s, 当前验证码的有效期为5min, 请您尽快进行验证"
    ) % {'code': code}
    send_email([to_mail], subject, html_content)

def verify(email: str, code: str):
    cache_code = get_code(email)
    if cache_code != code:
        raise ValidationError("Verification code error")

def set_code(email: str, code: str):
    """设置code"""
    cache.set(email, code, _code_ttl.seconds)

def get_code(email: str):
    """获取code"""
    return cache.get(email)


from functools import wraps
from django.shortcuts import redirect
from django.contrib import messages
from django.core.exceptions import PermissionDenied


def teacher_required(view_func):
    """
    装饰器：仅允许身份为'老师'（或超级管理员）的用户访问
    """
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        # 检查是否登录
        if not request.user.is_authenticated:
            messages.info(request, "请先登录！")
            return redirect('login')  # 请确保 'login' 是你路由表里的正确 name

        # 检查身份 (超级管理员默认也放行，方便后台调试)
        if request.user.is_teacher or request.user.is_superuser:
            return view_func(request, *args, **kwargs)

        # 身份不符的处理
        messages.warning(request, "权限不足：只有老师才能访问此页面！")
        return redirect('home')  # 踢回首页，或者使用 raise PermissionDenied 抛出403页面

    return _wrapped_view


def student_required(view_func):
    """
    装饰器：仅允许身份为'学生'（或超级管理员）的用户访问
    """
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if not request.user.is_authenticated:
            messages.info(request, "请先登录！")
            return redirect('login')

        if request.user.is_student or request.user.is_superuser:
            return view_func(request, *args, **kwargs)

        messages.warning(request, "权限不足：只有学生才能访问此页面！")
        return redirect('home')

    return _wrapped_view

