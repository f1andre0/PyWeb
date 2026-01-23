from django.db import models
from django.contrib.auth import get_user_model

User = get_user_model()


class Message(models.Model):
    # 建立索引，加快按房间查询历史记录的速度
    room_name = models.CharField(max_length=255, db_index=True)

    # 关联用户，使用 SET_NULL 即使账户删除也能保留发言记录
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='messages')

    content = models.TextField()
    timestamp = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['timestamp']  # 默认按时间正序
        indexes = [
            # 复合索引：最常见的查询是“查找某个房间最近的消息”
            models.Index(fields=['room_name', '-timestamp']),
        ]

    def __str__(self):
        return f"{self.user}: {self.content[:20]}"