from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils.timezone import now
from django.urls import reverse
from LGweb.utils import get_current_site
from django.conf import settings


class WebUser(AbstractUser):
    nickname = models.CharField('昵称', max_length=100, blank=True)
    creation_time = models.DateTimeField('创建时间', default=now)
    last_modify_time = models.DateTimeField('最后修改日期', default=now)
    source = models.CharField('注册源', max_length=100, blank=True)

    def __str__(self):
        return self.username or self.email

    # 定义模型实例的“官方”URL
    def get_absolute_url(self):
         return reverse('article:author_detail', kwargs={'author_name': self.username})

    def get_full_url(self):
        site = get_current_site().domain
        scheme = 'https' if not settings.DEBUG else 'http'
        return f"{scheme}://{site}{self.get_absolute_url()}"

    class Meta:
        ordering = ['-id']
        verbose_name = '用户'
        verbose_name_plural = verbose_name
        get_latest_by = 'id'

class Favorite(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    job_id = models.CharField(max_length=50)  # 存MongoDB的 ObjectId 字符串
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user', 'job_id')
        verbose_name = "关注岗位"
        verbose_name_plural = verbose_name
