from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils.timezone import now


class OAuthUser(models.Model):
    author = models.ForeignKey (
        settings.AUTH_USER_MODEL,
        verbose_name='关联用户',
        blank=True,
        null=True,
        related_name='oauthuser',
        on_delete=models.CASCADE
    )
    openid = models.CharField(max_length=50)
    nickname = models.CharField(max_length=50, verbose_name='昵称')
    token = models.CharField(max_length=150, null=True, blank=True)
    picture = models.CharField(max_length=350, blank=True, null=True)
    type = models.CharField(blank=False, null=False, max_length=50)
    email = models.CharField(max_length=50, null=True, blank=True)
    metadata = models.TextField(null=True, blank=True)
    creation_time = models.DateTimeField('创建时间', default=now)
    last_modify_time = models.DateTimeField('修改时间',auto_now=True)

    def __str__(self):
        return self.nickname

    class Meta:
        verbose_name = 'oauth'
        verbose_name_plural = verbose_name
        ordering = ['-creation_time']

# 网站在第三方平台注册的应用信息
class OAuthConfig(models.Model):
    # (value, human-readable name)
    TYPE = (
        ('weibo', '微博'),
        ('google', '谷歌'),
        ('github', 'GitHub'),
        ('facebook', '脸书'),
        ('qq', 'QQ'),
    )
    type = models.CharField('类型', max_length=10, choices=TYPE)
    appkey = models.CharField(max_length=200, verbose_name='AppKey')
    appsecret = models.CharField(max_length=200, verbose_name='AppSecret')
    callback_url = models.CharField(
        max_length=200,
        verbose_name=('回调地址'),
        blank=False
    )
    is_enable = models.BooleanField(
        '是否启用',
        default=True,
        blank=False,
        null=False
    )
    creation_time = models.DateTimeField('创建时间', default=now)
    last_modify_time = models.DateTimeField('修改时间', default=now)

    # 确保每种Oauth只能有一条有效配置
    def clean(self):
        if OAuthConfig.objects.filter(type=self.type).exclude(id=self.id).count():
            raise ValidationError((self.type + ('已经存在')))

    def __str__(self):
        return self.type

    class Meta:
        verbose_name = 'oauth配置'
        verbose_name_plural = verbose_name
        ordering = ['-creation_time']

