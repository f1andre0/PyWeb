from django.conf import settings
from django.db import models
from django.utils.timezone import now

from article.models import Article

class Comment(models.Model):
    body = models.TextField('正文', max_length=300)
    creation_time = models.DateTimeField('创建时间', default=now)
    last_modify_time = models.DateTimeField('上次更新时间', auto_now=True)

    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name='作者',
        on_delete=models.CASCADE
    )

    article = models.ForeignKey(
        Article,
        verbose_name='文章',
        on_delete=models.CASCADE
    )

    # # 仅支持一级回复（parent_comment 指向原始评论）
    parent_comment = models.ForeignKey(
        'self',
        related_name='children',
        verbose_name='父级评论',
        blank=True,
        null=True,
        on_delete=models.CASCADE
    )

    is_enable = models.BooleanField(
        '是否审核',
        default=False,
        blank=False,
        null=False
    )

    class Meta:
        ordering = ['-creation_time']
        verbose_name = '评论'
        verbose_name_plural = verbose_name
        get_latest_by = 'id'
        indexes = [
            models.Index(fields=['article', '-creation_time']),
            models.Index(fields=['author', '-creation_time']),
            models.Index(fields=['parent_comment', '-creation_time']),
            models.Index(fields=['is_enable', '-creation_time']),
        ]

    def __str__(self):
        return f'[{self.author}] {self.body[:30]}'