import logging
from celery import shared_task
from celery.exceptions import SoftTimeLimitExceeded, TimeLimitExceeded
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from .models import ChatMessage, ChatSession, SecurityAuditLog
from .provider_adapters import QwenAdapter
from .stream_dispatcher import push_sse_group
from .exceptions import LLMNetworkError, LLMRateLimitError, LLMConfigurationError
from .utils import estimate_token_count  # 导入上面的工具

logger = logging.getLogger(__name__)

# 适配器映射表, 支持多提供商扩展
ADAPTER_MAP = {
    "qwen": QwenAdapter,
}


def build_complete_context(session_id: int, current_ai_msg_id: int) -> list:
    """
    为 LLM 构建完整的对话上下文（历史 + 当前问题）：System -> History -> Current User Prompt
    """
    # 初始化空消息列表
    messages = []

    # System Prompt
    # messages.append({"role": "system", "content": "你是一个专业的AI助手..."})

    # 找到 触发本次 AI 回复的 user 消息
    current_user_msg = ChatMessage.objects.filter(
        session_id=session_id,
        pk__lt=current_ai_msg_id,
        role="user",
        is_deleted=False
    ).last()

    if not current_user_msg:
        raise ValueError("上下文异常：未找到触发本次生成的用户提问")

    # 查找历史记录 (不包含当前的 user_msg)
    # 限制 20 条，按时间正序
    history_qs = ChatMessage.objects.filter(
        session_id=session_id,
        pk__lt=current_user_msg.pk,  # 小于当前提问的消息
        is_deleted=False
    ).order_by('-created_at')[:20]  # 先倒序取最近20条

    # 转回正序
    history = list(history_qs)[::-1]

    # 还原历史上下文
    for h in history:
        messages.append({"role": h.role, "content": h.content})

    # 追加当前提问
    messages.append({"role": "user", "content": current_user_msg.content})

    return messages


def safe_push_sse(user_id, event_type, data):
    """
    安全封装 SSE 推送，防止网络异常中断主流程
    """
    if not user_id:
        return
    try:
        push_sse_group(user_id=user_id, event_type=event_type, data=data)
    except Exception as e:
        # 只记录日志，不抛出异常，保证生成主流程继续
        logger.warning(f"SSE 推送失败: user_id={user_id}, event={event_type}, err={e}")


@shared_task(
    bind=True,  # 允许使用 self.celery
    max_retries=3,  # 最多重试
    default_retry_delay=5, # 重试间隔
    soft_time_limit=300,  # 软超时
    time_limit=310  # 硬超时
)
def generate_response_task(self, assistant_message_id: int, provider_name: str):
    """用于生成AI回答和进行SSE分发"""

    # 初始化变量，确保异常处理时可用
    session_id = None
    user_id = None
    try:
        # 得到之前的AI回答的站位消息
        msg = ChatMessage.objects.select_related("session__user").get(pk=assistant_message_id)
        # 得到消息对应的sessionID
        session_id = msg.session_id
        # 安全获取 user_id
        user_id = msg.session.user.id if (msg.session and msg.session.user) else None

        # 构建上下文
        messages_context = build_complete_context(session_id, assistant_message_id)

        # 状态更新：Generating
        ChatMessage.objects.filter(pk=msg.pk).update(status="generating", start_time=timezone.now())

        # 初始化适配器
        adapter_cls = ADAPTER_MAP.get(provider_name)
        if not adapter_cls:
            raise LLMConfigurationError(f"不支持的提供商: {provider_name}")

        # 初始化 LLM 客户端
        adapter = adapter_cls(provider_name)

        # 流式生成
        full_content = []
        seq = 0

        # 传递 timeout 给 adapter, timeout尚未在adapters中处理, 后期优化
        for chunk in adapter.stream_response(messages=messages_context, timeout=290):

            # 安全推送 SSE
            safe_push_sse(user_id, "messageDelta", {
                "message_id": msg.pk,
                "delta": chunk,
                "seq": seq
            })

            # 内存缓冲
            full_content.append(chunk)
            seq += 1

        # 生成结束处理, 得到最终完整回答
        final_text = "".join(full_content)

        # 精确计算 Token
        estimated_output_tokens = estimate_token_count(final_text)

        with transaction.atomic():
            # 更新消息
            msg.content = final_text
            msg.status = "completed"
            msg.output_tokens = estimated_output_tokens
            msg.end_time = timezone.now()
            msg.save(update_fields=["content", "status", "output_tokens", "end_time"])

            # 更新 Session 统计
            ChatSession.objects.filter(pk=session_id).update(
                total_output_tokens=F('total_output_tokens') + estimated_output_tokens,
                updated_at=timezone.now()
            )

        # 推送完成事件
        safe_push_sse(user_id, "messageComplete", {
            "message_id": msg.pk,
            "status": "completed",
            "output_tokens": estimated_output_tokens
        })

        # 审计
        SecurityAuditLog.objects.create(
            user_id=user_id,  # 使用 ID 避免对象未加载
            action="generate_response_completed",
            meta={
                "message_id": msg.pk,
                "provider": provider_name,
                "tokens": estimated_output_tokens
            }
        )

    except SoftTimeLimitExceeded:
        # Celery 软超时：还有一点时间做收尾
        logger.error(f"任务软超时: msg_id={assistant_message_id}")
        handle_final_failure(assistant_message_id, "生成超时，请缩短输入或重试", user_id)

    except (LLMNetworkError, LLMRateLimitError) as exc:
        logger.warning(f"可重试错误: {exc}")
        try:
            raise self.retry(exc=exc)
        except Exception:
            handle_final_failure(assistant_message_id, str(exc), user_id)

    except Exception as exc:
        logger.exception("任务未预期异常")
        # 确保捕获所有异常，包括 TimeLimitExceeded
        handle_final_failure(assistant_message_id, str(exc), user_id)


def handle_final_failure(msg_id, error_msg, user_id):
    """
    统一处理最终失败逻辑
    """
    try:
        # 标记工作状态
        ChatMessage.objects.filter(pk=msg_id).update(
            status="error",
            error_info=str(error_msg)[:500]  # 截断防止太长
        )

        # 推送前端
        safe_push_sse(user_id, "messageError", {
            "message_id": msg_id,
            "error": "服务暂时不可用，请稍后重试"  # 对用户展示友好信息
        })
    except Exception as e:
        logger.error(f"Failure handler crashed: {e}")