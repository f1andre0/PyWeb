from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.contrib.auth.decorators import login_required
from .models import Notification
from .utils import sse_push
from django.shortcuts import get_object_or_404
from django.utils.timezone import localtime
import json

@login_required
@require_http_methods(["POST"])
def mark_read(request, notif_id):
    notif = get_object_or_404(Notification, id=notif_id, user=request.user)
    if not notif.is_read:
        notif.mark_read()
    # 实时同步给前端 SSE
    sse_push(
        request.user,
        data={
            "type": "read_sync",
            "notif_id": notif.id
        },
        eventType='readSync',
    )
    return JsonResponse({"status": "ok"})


@login_required
@require_http_methods(["POST"])
def markReadBatch(request):
    try:
        body = json.loads(request.body)
        ids = body.get("ids", [])
    except Exception:
        return JsonResponse({"error": "Invalid JSON"}, status=400)

    if not ids:
        return JsonResponse({"error": "No notification ids"}, status=400)

    qs = Notification.objects.filter(id__in=ids, user=request.user, is_read=False)
    updated_ids = list(qs.values_list("id", flat=True))

    qs.update(is_read=True)

    # 实时推送给 SSE 客户端
    for nid in updated_ids:
        sse_push(
            request.user,
            data={
                "type": "read_sync",
                "notif_id": nid
            },
            eventType='readSync',
        )

    return JsonResponse({"status": "ok", "updated_ids": updated_ids})


@login_required
def get_unread_notifications(request):
    # 获取当前用户的未读消息，按时间倒序
    notifs = Notification.objects.filter(user=request.user, is_read=False).order_by('-created_at')

    # 返回包裹JSON对象的列表
    data = []
    for n in notifs:
        data.append({
            "notif_id": n.id,
            "title": n.title,
            "content": n.content,
            "type": "comment",
            "created_at": localtime(n.created_at).strftime("%Y-%m-%d %H:%M:%S"),
        })

    return JsonResponse({"notifications": data})
