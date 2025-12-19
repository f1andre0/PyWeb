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

