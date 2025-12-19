import json
import asyncio
from channels.generic.http import AsyncHttpConsumer
import logging

logger = logging.getLogger(__name__)

HEARTBEAT_INTERVAL = 25
#
# class SseConsumer(AsyncHttpConsumer):
#     async def handle(self, body):
#
#         user = self.scope.get("user")
#         if not user or user.is_anonymous:
#             await self.send_response(401, b"Unauthorized")
#             return
#
#         self.user = user
#         self.group_name = f"user_sse_{user.id}"
#         self.keep_running = True
#
#         print(f"--- [SSE CONNECT] user = {user.id}")
#
#         await self.channel_layer.group_add(self.group_name, self.channel_name)
#
#         await self.send_headers(headers=[
#             (b"Content-Type", b"text/event-stream"),
#             (b"Cache-Control", b"no-cache"),
#             (b"Connection", b"keep-alive"),
#             (b"X-Accel-Buffering", b"no"),
#         ])
#
#         # Initial Ack
#         payload = json.dumps('connect successfully')
#         text = f"data: {payload}\n\n".encode("utf-8")
#         await self.send_body(text, more_body=True)
#
#         try:
#             while self.keep_running:
#                 print("access while")
#                 try:
#                     message = await asyncio.wait_for(
#                         self.channel_layer.receive(self.channel_name),
#                         timeout=HEARTBEAT_INTERVAL
#                     )
#
#                     print(message)
#
#                     msg_type = message.get("type")
#
#                     if msg_type == "http.disconnect":
#                         print(f"--- [SSE DISCONNECT] user = {user.id}")
#                         break
#
#                     elif msg_type == "notify":
#                         payload = json.dumps(message.get("data"), ensure_ascii=False)
#                         text = f"data: {payload}\n\n".encode("utf-8")
#                         await self.send_body(text, more_body=True)
#
#                 except asyncio.TimeoutError:
#                     # Heartbeat
#                     try:
#                         await self.send_body(
#                             b"event: ping\ndata: 1\n:hb\n\n",
#                             more_body=True
#                         )
#                     except Exception:
#                         print(f"[SSE] heartbeat fail")
#                         break
#
#                 await asyncio.sleep(0.01)
#
#         finally:
#             print(f"--- [SSE CLEANUP] user = {user.id}")
#             await self.channel_layer.group_discard(self.group_name, self.channel_name)

import json
import asyncio  # 1. 引入 asyncio
from channels.generic.websocket import AsyncConsumer
from channels.exceptions import StopConsumer


class SseConsumer(AsyncConsumer):

    # 收到http请求时调用, 鉴权
    async def http_request(self, message):
        user = self.scope["user"]
        if not user or user.is_anonymous:
            # 发送HTTP响应头,
            await self.send({
                "type": "http.response.start",
                "status": 401,
                "headers": []
            })
            await self.send({"type": "http.response.body"})  # 401
            return

        self.user = user
        self.group_name = f"user_sse_{user.id}"

        # 加入组
        await self.channel_layer.group_add(self.group_name, self.channel_name)

        # 发送响应头
        await self.send({
            "type": "http.response.start",
            "status": 200,
            "headers": [
                (b"Content-Type", b"text/event-stream"),
                (b"Cache-Control", b"no-cache"),
                (b"Connection", b"keep-alive"),
                (b"X-Accel-Buffering", b"no"),
            ],
        })

        # 发送连接成功消息（这也是一种首推）
        await self.send({
            "type": "http.response.body",
            "body": b": connected\n\n",
            "more_body": True,
        })

        # 2. 启动心跳任务 (非阻塞)
        # 创建一个后台任务，每隔一段时间发送一次心跳
        self.keepalive_task = asyncio.create_task(self.send_keepalive())

    # --- 心跳循环任务 ---
    async def send_keepalive(self):
        try:
            while True:
                # 每 15 秒发送一次 (Nginx 默认超时通常是 60s，设置 15-30s 比较稳妥)
                await asyncio.sleep(15)

                # 发送 SSE 注释 (以冒号开头)，浏览器会自动忽略，不会触发 onmessage
                # 作用仅仅是保持 TCP 连接活跃
                await self.send({
                    "type": "http.response.body",
                    "body": b": ping\n\n",
                    "more_body": True,
                })
        except asyncio.CancelledError:
            # 任务被取消时正常退出
            pass
        except Exception as e:
            # 发生其他错误打印日志
            print(f"SSE Keepalive Error: {e}")

    # 推送消息
    async def notify(self, event):
        eventType = event["eventType"].encode()
        payload = json.dumps(event["data"], ensure_ascii=False).encode()
        await self.send({
            "type": "http.response.body",
            "body": b"event: " + eventType + b'\n' +
                    b"data: " + payload + b"\n\n",
            "more_body": True
        })

    # 客户端断开
    async def http_disconnect(self, event):
        # 3. 清理任务：如果不取消，任务会在后台一直跑直到报错
        if hasattr(self, 'keepalive_task'):
            self.keepalive_task.cancel()
            try:
                await self.keepalive_task
            except asyncio.CancelledError:
                pass

        await self.channel_layer.group_discard(self.group_name, self.channel_name)
        raise StopConsumer()





