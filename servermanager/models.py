from django.db import models


class EmailSendLog(models.Model):
    emailto = models.CharField('收件人', max_length=300)
    title = models.CharField('邮件标题', max_length=2000)
    content = models.TextField('邮件内容')
    send_result = models.BooleanField('结果', default=False)
    creation_time = models.DateTimeField('创建时间', auto_now_add=True)

    def __str__(self):
        return self.title

    class Meta:
        verbose_name = '邮件发送日志'
        verbose_name_plural = verbose_name
        ordering = ['-creation_time']


# notifications/models.py
from django.conf import settings

class Notification(models.Model):
    # 选择类型, 便于后期进行拓展通知类型
    NOTIF_TYPES = (
        ("comment", "评论"),
        ("reply", "回复"),
        ("system", "系统消息"),
    )

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    notif_type = models.CharField('通知类型',max_length=20, choices=NOTIF_TYPES)
    title = models.CharField('主题',max_length=200, blank=True)
    content = models.TextField(verbose_name='内容')
    created_at = models.DateTimeField(verbose_name='创建时间',auto_now_add=True)

    is_read = models.BooleanField(verbose_name='是否阅读',default=False)
    pushed = models.BooleanField(verbose_name='是否推送',default=False)

    class Meta:
        verbose_name = '通知推送'
        verbose_name_plural = verbose_name
        ordering = ['-created_at']
        indexes = [
            # 核心索引：用于“我的通知列表”页面，按用户和时间排序
            models.Index(fields=['user', '-created_at']),
            # 核心索引：用于快速获取“未读通知数量”
            models.Index(fields=['user', 'is_read']),
            # 辅助索引：用于SSE推送时，找到所有未推送的通知
            models.Index(fields=['pushed', 'created_at']),
        ]

    def __str__(self):
        # 更友好的字符串表示
        if self.title:
            return self.title
        return f"{self.get_notif_type_display()} - {self.user.username}"

    def mark_read(self):
        """
        将通知标记为已读。
        返回 True 如果状态被改变，False 如果本身已是已读。
        """
        if not self.is_read:
            self.is_read = True
            self.save(update_fields=["is_read"])
            return True
        return False

