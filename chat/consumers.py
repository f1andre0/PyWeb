import json
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from .models import Message
from django.contrib.auth import get_user_model

User = get_user_model()


class ChatConsumer(AsyncWebsocketConsumer):

    async def connect(self):
        self.room_name = self.scope['url_route']['kwargs']['room_name']
        self.room_group_name = f'chat_{self.room_name}'

        # 加入 Redis 组
        await self.channel_layer.group_add(
            self.room_group_name,
            self.channel_name
        )
        await self.accept()

        # 连接成功后，立即推送最近 50 条历史记录
        await self.send_history_messages()

    async def disconnect(self, close_code):
        await self.channel_layer.group_discard(
            self.room_group_name,
            self.channel_name
        )

    # 收到前端消息 -> 存 MySQL -> 广播 Redis
    async def receive(self, text_data):
        text_data_json = json.loads(text_data)
        message = text_data_json.get('message', '').strip()
        if not message:
            return
        if len(message) > 1000:
            return

        # 获取用户对象 (scope中只有SimpleUser，保险起见重新获取或直接使用)
        user = self.scope["user"]
        if not user.is_authenticated:
            await self.close()
            return


        # 异步调用同步的 ORM 保存数据
        saved_msg = await self.save_message(user, self.room_name, message)

        # 广播消息
        await self.channel_layer.group_send(
            self.room_group_name,
            {
                'type': 'chat_message',
                'message': saved_msg.content,
                'username': user.username,
                'timestamp': saved_msg.timestamp.strftime('%Y-%m-%d %H:%M:%S')
            }
        )

    # 发送消息给 WebSocket
    async def chat_message(self, event):
        await self.send(text_data=json.dumps({
            'type': 'new_message',  # 标记消息类型
            'message': event['message'],
            'username': event['username'],
            'timestamp': event['timestamp']
        }))

    # --- 数据库操作封装 (必须使用 @database_sync_to_async) ---

    @database_sync_to_async
    def save_message(self, user, room, content):
        return Message.objects.create(user=user, room_name=room, content=content)

    @database_sync_to_async
    def get_last_50_messages(self, room_name):
        # 使用 select_related 避免 N+1 查询问题
        return list(Message.objects.filter(room_name=room_name).select_related('user').order_by('-timestamp')[:50])

    async def send_history_messages(self):
        # 获取历史记录（注意：数据库查出来是倒序的，需要反转回正序发送）
        messages = await self.get_last_50_messages(self.room_name)

        # 将历史记录一次性推给前端，或者逐条推送
        history_data = []
        for msg in reversed(messages):  # 翻转列表，按时间旧->新
            history_data.append({
                'message': msg.content,
                'username': msg.user.username if msg.user else "Unknown",
                'timestamp': msg.timestamp.strftime('%Y-%m-%d %H:%M:%S')
            })

        # 发送历史记录包
        if history_data:
            await self.send(text_data=json.dumps({
                'type': 'history',  # 前端根据这个类型来区别是“新消息”还是“历史记录”
                'data': history_data
            }))