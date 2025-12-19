import logging
from haystack.forms import SearchForm

# 获取日志记录器
logger = logging.getLogger(__name__)

class SafeSearchForm(SearchForm):

    def clean_q(self):
        """
        优先执行：清洗数据
        """
        data = self.cleaned_data['q']

        # 1. 长度保护
        if len(data) > 50:
            data = data[:50]

        # 2. 也可以在这里把所有空格去掉，防止用户搜 "  "
        # data = data.strip()

        return data

    def search(self):
        """
        后执行：业务逻辑
        """
        # 调用父类 Haystack 的搜索逻辑（此时使用的是 clean_q 处理过的数据）
        datas = super().search()

        # 记录日志
        if self.is_valid() and self.cleaned_data.get('q'):
            logger.info(f"User search: {self.cleaned_data['q']}")

        return datas