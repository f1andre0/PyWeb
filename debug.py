import os
import django

# 设置 Django 配置模块
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "LGweb.settings")

# 初始化 Django
django.setup()
from ai.models import ModelProvider,ApiKey
from ai.utils import ApiKeyManager

qwen = ModelProvider.objects.get(name='qwen')
ApiKey = ApiKey.objects.get(provider=qwen)
key = ApiKeyManager.get_key_for_provider('qwen')

print(key.api_key)
print (qwen)