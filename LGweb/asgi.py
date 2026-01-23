"""
ASGI config for LGweb project.

It exposes the ASGI callable as a module-level variable named ``application``.

For more information on this file, see
https://docs.djangoproject.com/en/5.2/howto/deployment/asgi/
"""

import os
from django.core.asgi import get_asgi_application
from django.urls import path, re_path
from channels.auth import AuthMiddlewareStack
from channels.routing import ProtocolTypeRouter, URLRouter
from django.contrib.staticfiles.handlers import ASGIStaticFilesHandler
import chat.routing

from servermanager.sse import SseConsumer

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'LGweb.settings')

import django
django.setup()

django_asgi_app = get_asgi_application()

django_asgi_app = ASGIStaticFilesHandler(django_asgi_app)

application = ProtocolTypeRouter({
    "http": AuthMiddlewareStack(
        URLRouter([
            path("sse/notify/", SseConsumer.as_asgi()),  # SSE
            re_path(r".*", django_asgi_app),             # 匹配所有其他 HTTP 请求
        ])
    ),
    "websocket": AuthMiddlewareStack(
        URLRouter(
            chat.routing.websocket_urlpatterns
        )
    ),
})