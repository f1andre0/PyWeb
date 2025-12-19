from LGweb.plugin_manage.base_plugin import BasePlugin
from LGweb.plugin_manage import hooks


class ViewCountPlugin(BasePlugin):
    """hookName: after_article_body_get"""
    PLUGIN_NAME = '文章浏览次数统计'
    PLUGIN_DESCRIPTION = '统计文章的浏览次数'
    PLUGIN_VERSION = '0.1.0'
    PLUGIN_AUTHOR = 'AI职造师'

    def register_hooks(self):
        hooks.register('after_article_body_get', self.record_view)

    def record_view(self, article, *args, **kwargs):
        article.viewed()


plugin = ViewCountPlugin()