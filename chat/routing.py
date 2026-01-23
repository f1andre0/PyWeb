from django.urls import re_path,path
from . import consumers

websocket_urlpatterns = [
    # 使用正则匹配房间名，例如 ws://domain/ws/chat/room1/
    re_path(r'ws/chat/(?P<room_name>\w+)/', consumers.ChatConsumer.as_asgi()),
]