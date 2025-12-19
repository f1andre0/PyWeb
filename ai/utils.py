from .models import ApiKey
from django.db.models import F
from django.utils import timezone
from django.db import  transaction
from .models import ChatMessage,ChatMessageChunk
import logging

logger = logging.getLogger(__name__)

class ApiKeyManager:
    """
    简单的 ApiKey 管理器（可放在 services 层）
    功能：
      按优先级 + usage_count 选择 key（简单轮询）
      败时标记 last_error_at，可在外部实现熔断/禁用
    """
    # 根据provider名称拿到所有key轮换使用
    @staticmethod
    def get_key_for_provider(provider_name: str) -> ApiKey:
        "返回的是ApiKey对象"
        keys_qs = ApiKey.objects.filter(provider__name=provider_name, is_active=True).order_by('priority', 'usage_count')
        key = keys_qs.first()
        if not key:
            raise RuntimeError(f"No active ApiKey for provider={provider_name}")
        # 原子更新 usage_count
        ApiKey.objects.filter(pk=key.pk).update(usage_count=F('usage_count') + 1)
        # refresh instance
        key.refresh_from_db() # 刷新对象状态
        return key

    @staticmethod
    def mark_key_error(api_key: ApiKey):
        api_key.last_error_at = timezone.now()
        api_key.save(update_fields=["last_error_at"])

    @staticmethod
    def disable_key(api_key: ApiKey):
        api_key.is_active = False
        api_key.save(update_fields=["is_active"])

def append_chunk_atomically(message_id: int, delta_text: str, set_status_to_generating=True):
    """
    安全地将流式片段（chunk）持久化到数据库
    原子地向 message 添加 chunk，避免并发冲突。
    用例：SSE 服务在每次收到一个 delta 时调用。
    """
    with transaction.atomic():
        msg = ChatMessage.objects.select_for_update().get(pk=message_id)
        # 可选脱敏（chunk 可能含敏感信息）
        delta_text = ChatMessage.mask_sensitive(delta_text)

        ChatMessageChunk.objects.create(message=msg, delta=delta_text)

        if set_status_to_generating and msg.status != "generating":
            msg.status = "generating"
            msg.save(update_fields=["status"])

import tiktoken
def estimate_token_count(text: str, model_name: str = "cl100k_base") -> int:
    """
    估算 Token 数量。
    优先使用 tiktoken，如果失败则回退到字符加权算法。
    """
    if not text:
        return 0
    try:
        encoding = tiktoken.get_encoding(model_name)
        return len(encoding.encode(text))
    except Exception:
        logger.warning("tiktoken 计算失败，使用回退算法")
        return int(len(text) // 3)  # 保守估计



