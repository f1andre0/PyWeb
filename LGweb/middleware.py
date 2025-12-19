import time

class PageLoadTimeMiddleware:
    def __init__(self, get_response=None):
        self.get_response = get_response

    def __call__(self, request):
        """只计算页面耗时并替换 <!!LOAD_TIMES!!>"""
        start_time = time.time()
        response = self.get_response(request)

        if not response.streaming:
            content_type = response.get('Content-Type', '')
            if 'text/html' in content_type:
                try:
                    cast_time = time.time() - start_time
                    load_time_str = f"{cast_time:.3f}"  # 保留3位小数
                    response.content = response.content.replace(
                        b'<!!LOAD_TIMES!!>', load_time_str.encode()
                    )
                except Exception:
                    pass

        return response
