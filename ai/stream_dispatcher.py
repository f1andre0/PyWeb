
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer

channel_layer = get_channel_layer()

def push_sse_group(user_id: int, event_type: str, data: dict):
    """
    同步上下文调用：把事件发送到 channels group，SseConsumer 会触发 notify。
    """
    group_name = f"user_sse_{user_id}"

    payload = {
        "type": "notify",
        "eventType": event_type,
        "data": data,
    }

    async_to_sync(channel_layer.group_send)(group_name, payload)