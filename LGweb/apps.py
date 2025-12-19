from django.apps import AppConfig
import os
from .celery import app as celery_app

class LGwebConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'LGweb'

    def ready(self):
        # 只在主进程导入 signals，防止 autoreload 重复注册
        if os.environ.get('RUN_MAIN') == 'true':
            import LGweb.signals
            print(">>> signals module imported in ready() <<<")
            from .plugin_manage.loader import load_plugins
            load_plugins()



