from haystack import indexes

from article.models import Article


class ArticleIndex(indexes.SearchIndex, indexes.Indexable):
    text = indexes.CharField(document=True, use_template=True)

    def get_model(self):
        return Article

    def index_queryset(self, using=None):
        """用于重建索引时选择哪些对象"""
        return self.get_model().objects.filter(status='p')