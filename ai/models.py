import re
import json
from django.db import models, transaction
from django.contrib.auth import get_user_model
from django.db.models import F
from django.utils import timezone
from django.conf import settings

User = get_user_model()

# 安全的尝试导入：若可用则加密 metadata 字段，否则使用普通 JSONField
try:
    from django_cryptography.fields import encrypt
    JSONFIELD = lambda **kwargs: encrypt(models.JSONField(**kwargs))
    ENCRYPTION_AVAILABLE = True
except Exception:
    JSONFIELD = lambda **kwargs: models.JSONField(**kwargs)
    ENCRYPTION_AVAILABLE = False

class ModelProvider(models.Model):
    """
    AI 模型提供商, 提供调用URL
    """
    name = models.CharField(max_length=64, unique=True)
    base_url = models.CharField(max_length=255, blank=True, null=True)
    description = models.TextField(blank=True, null=True)

    supported_models = models.JSONField(
        default=["qwen-turbo", "qwen-plus", "qwen-max"],
        help_text="允许调用的模型名称列表，例如：['qwen-turbo', 'qwen-plus']"
    )

    default_model = models.CharField(max_length=64, blank=True, null=True,default='qwen-plus')

    def __str__(self):
        return self.name

class ApiKey(models.Model):
    """
    存储 API Key，并保存使用统计 / 优先级
    """
    provider = models.ForeignKey(ModelProvider, on_delete=models.CASCADE, related_name="api_keys") # 一个provider可以有多key
    api_key = models.CharField(max_length=512)
    is_active = models.BooleanField(default=True)  # 是否启用
    priority = models.IntegerField(default=100)  # 值越小优先级越高
    usage_count = models.BigIntegerField(default=0)  # 使用次数
    last_error_at = models.DateTimeField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=["provider", "is_active", "priority"]),
        ]

    def __str__(self):
        return f"{self.provider.name} - {self.api_key[:8]}..."


class ChatSession(models.Model):
    """
    聊天会话
    """
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="chat_sessions")
    title = models.CharField(max_length=255, default="未命名会话")

    is_archived = models.BooleanField(default=False)  # 是否归档, 后期进行回收删除处理
    is_active = models.BooleanField(default=True) # 是否活跃, 防止对已关闭的会话继续追加消息
    is_deleted = models.BooleanField(default=False)

    # 模型快照, 用于回放/复现
    provider = models.ForeignKey(ModelProvider, on_delete=models.SET_NULL, null=True, blank=True) # 即使Provider被删除, 会话仍然被保留
    model_name = models.CharField(max_length=128, default="default")

    temperature = models.FloatField(default=0.7)
    max_tokens = models.IntegerField(default=2048)

    # Token 统计, views中使用 F()做原子更新
    total_input_tokens = models.BigIntegerField(default=0)
    total_output_tokens = models.BigIntegerField(default=0)

    created_at = models.DateTimeField(auto_now_add=True) # 创建时间
    updated_at = models.DateTimeField(auto_now=True)  # 调用时间

    class Meta:
        indexes = [
            models.Index(fields=["user", "updated_at"]),
        ]

    def __str__(self):
        return f"{self.user.username} - {self.title}"


class ChatMessage(models.Model):
    """
    单条消息（短文本保存在这里，长文本会被拆分到 ChatMessageLargeText）
    """
    # 当前message的角色来源
    ROLE_CHOICES = [
        ("user", "用户"),
        ("assistant", "助手"),
        ("system", "系统"),
        ("tool", "工具"),
    ]
    # 当前message的生成状态
    STATUS_CHOICES = [
        ("pending", "等待中"),
        ("generating", "生成中"),
        ("completed", "完成"),
        ("error", "错误"),
    ]
    # 属于的会话
    session = models.ForeignKey(ChatSession, on_delete=models.CASCADE, related_name="messages")
    role = models.CharField(max_length=20, choices=ROLE_CHOICES)
    content = models.TextField(blank=True, null=True)
    message_type = models.CharField(max_length=50, default="text", help_text="text/code/table/img/tool_call/final_answer")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")

    # token 计数（由生成服务填写）
    input_tokens = models.IntegerField(default=0)
    output_tokens = models.IntegerField(default=0)

    # 加密存储元数据, 非结构化附加信息
    metadata = JSONFIELD(default=dict, blank=True, null=True)

    created_at = models.DateTimeField(auto_now_add=True)
    end_time = models.DateTimeField(blank=True, null=True)
    start_time = models.DateTimeField(blank=True, null=True)

    is_deleted = models.BooleanField(default=False, verbose_name="是否删除")
    error_info = models.TextField(null=True, blank=True, verbose_name="错误信息")

    class Meta:
        indexes = [
            models.Index(fields=["session", "created_at"]),  # 查询单会话按时间分页
            models.Index(fields=["role"]),
            models.Index(fields=["status"]),
        ]
        ordering = ["created_at"]

    def __str__(self):
        snippet = (self.content or "")[:80]
        return f"[{self.role}] {snippet}"

    # 敏感信息脱敏规则, 可拓展
    SENSITIVE_PATTERNS = {
        "phone": re.compile(r"\b1[3-9]\d{9}\b"),
        "email": re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
        # 添加更多模式
    }

    # 输入文本依次应用所有脱敏规则, 将匹配内容替换为 "***"
    @classmethod
    def mask_sensitive(cls, text: str) -> str:
        if not text:
            return text
        s = text
        for _, patt in cls.SENSITIVE_PATTERNS.items():
            s = patt.sub("***", s)
        return s

    def save(self, *args, **kwargs):
        """
        覆写 save：
          1) 脱敏短文本（content）
          2) 如果 content 很大，延迟到 ChatMessageLargeText
          3) 原子更新 session 的 token 统计（使用 F()，避免并发覆盖）
        """
        # 内容脱敏
        if self.content:
            self.content = self.mask_sensitive(self.content)

        # 先保存短文本（如果非常大，会转移出去）
        super().save(*args, **kwargs)

        # 如果 content 超过阈值，则迁移到 ChatMessageLargeText（避免主表膨胀）
        #    这里阈值可以调：例如 5000 或 10000 字符
        LARGE_TEXT_THRESHOLD = getattr(settings, "CHAT_LARGE_TEXT_THRESHOLD", 4000)

        if self.content and len(self.content) > LARGE_TEXT_THRESHOLD:
            # create or update the large text holder
            ChatMessageLargeText.objects.update_or_create(
                message=self,
                defaults={"content": self.content}
            )
            #清空主表内容，减少主表大小
            ChatMessage.objects.filter(pk=self.pk).update(content="")

        # 4. 原子更新session token 统计
        if self.input_tokens or self.output_tokens:
            ChatSession.objects.filter(pk=self.session_id).update(
                total_input_tokens=F('total_input_tokens') + self.input_tokens,
                total_output_tokens=F('total_output_tokens') + self.output_tokens
            )

class ChatMessageLargeText(models.Model):
    """
    当消息非常长时，把正文移到这里，保持 ChatMessage 轻量化
    """
    message = models.OneToOneField(ChatMessage, on_delete=models.CASCADE, related_name="large_text")
    content = models.TextField()

    class Meta:
        indexes = [
            models.Index(fields=["message"]),
        ]

    def __str__(self):
        return f"LargeText for msg {self.message_id}"

class ChatMessageChunk(models.Model):
    """
    流式片段（SSE/流式输出时，每个 delta 作为一行追加）
    在写入时应使用事务+select_for_update 来避免并发冲突
    """
    message = models.ForeignKey(ChatMessage, on_delete=models.CASCADE, related_name="chunks")
    delta = models.TextField()  # 增量文本
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=["message", "created_at"]),
        ]

    def __str__(self):
        return f"Chunk ({self.message_id}) @ {self.created_at}"


class MessageReference(models.Model):
    """
    追踪某条消息引用了哪些外部文档/段落（用于 RAG 回溯）
    ref_id 可对应向量库的 id，或文档库的唯一标识
    """
    message = models.ForeignKey(ChatMessage, on_delete=models.CASCADE, related_name="references")
    ref_title = models.CharField(max_length=512)
    ref_id = models.CharField(max_length=512)
    score = models.FloatField(default=0.0)  # 相似度分数
    meta = models.JSONField(default=dict, blank=True, null=True)

    class Meta:
        indexes = [
            models.Index(fields=["ref_id"]),
            models.Index(fields=["message"]),
        ]

    def __str__(self):
        return f"{self.ref_title} ({self.score})"


class ChatAttachment(models.Model):
    """
    为消息附加文件（图片，pdf，音频等）
    注意：生产中尽量把文件存储到对象存储（S3 / OSS）并仅保存路径
    """
    message = models.ForeignKey(ChatMessage, on_delete=models.CASCADE, related_name="attachments")
    file = models.FileField(upload_to="chat/files/")
    file_name = models.CharField(max_length=255, blank=True, null=True)
    file_type = models.CharField(max_length=50, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=["message"]),
        ]

    def __str__(self):
        return f"Attachment {self.file_name or self.pk}"

class SecurityAuditLog(models.Model):
    """
    记录敏感或重要操作的审计日志（单独表，避免污染业务数据表）
    """
    user = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)
    action = models.CharField(max_length=512)
    ip = models.GenericIPAddressField(null=True, blank=True)
    meta = models.JSONField(default=dict, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=["user", "created_at"]),
        ]

    def __str__(self):
        return f"{self.action} @ {self.created_at}"
