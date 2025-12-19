from django.urls import path
from .sse import SseConsumer

sse_urlpatterns = [
    # SSE 推送入口
    path("sse/notify/", SseConsumer.as_asgi(), name="sse_notify"),
]