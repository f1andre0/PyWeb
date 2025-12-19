import json
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync  # 同步代码中调用异步函数。
from .models import Notification
from LGweb.settings import r
from django.utils.timezone import localtime

def sse_push(user, data, eventType, type='notify'):
    """
    推送通知到指定用户 SSE 通道
    如果用户未在线，则存入离线缓存
    """
    layer = get_channel_layer()
    group_name = f"user_sse_{user.id}"

    print(f"--- [SSE DEBUG] 准备推送到组: {group_name} ---")
    print(f"--- [SSE DEBUG] 数据内容: {data} ---")

    try:
        async_to_sync(layer.group_send)(
            group_name,
            {
                "type": type,
                "data": data,
                "eventType": eventType,
            }
        )
        print(f"--- [SSE DEBUG] 已尝试推送消息给在线用户 {user.username} ---")

    except Exception as e:
        print(f"!!! [SSE ERROR] 推送到底层失败: {e}")

    # 标记为已推送
    if "notif_id" in data:
        Notification.objects.filter(id=data["notif_id"]).update(pushed=True)


# 发布逻辑
def push_comment_notification(comment):
    # 顶级评论
    if comment.parent_comment is None:
        target_user = comment.article.author
        title = f"{comment.author.username} 评论了你的文章"
    else:
        target_user = comment.parent_comment.author
        title = f"{comment.author.username} 回复了你的评论"

    notif = Notification.objects.create(
        user=target_user,
        notif_type="comment",
        title=title,
        content=comment.body,
        pushed=False,
    )

    sse_push(
        target_user,
        data={
        "notif_id": notif.id,
        "title": notif.title,
        "content": notif.content,
        "type": "comment",
        "created_at": localtime(notif.created_at).strftime("%Y-%m-%d %H:%M:%S"),
        },
        eventType='notification',
    )
