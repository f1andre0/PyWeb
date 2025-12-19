from django_elasticsearch_dsl import Document, fields
from django_elasticsearch_dsl.registries import registry
from elasticsearch_dsl import analyzer

from .models import Article, Category
from accounts.models import WebUser

html_strip_ik = analyzer(
    'html_strip_ik',
    tokenizer="ik_max_word",
    filter=["lowercase"],
    char_filter=["html_strip"]
)

@registry.register_document
class ArticleDocument(Document):

    title = fields.TextField(
        analyzer='ik_max_word',
        search_analyzer='ik_smart',
        fields={'keyword': fields.KeywordField()},
    )
    body = fields.TextField(
        analyzer=html_strip_ik,
        search_analyzer='ik_smart'
    )

    author_username = fields.TextField(
        fields={'keyword': fields.KeywordField()},
    )
    category_name = fields.TextField(
        fields={'keyword': fields.KeywordField()},
    )

    suggest = fields.CompletionField()

    views = fields.IntegerField()
    pub_time = fields.DateField()

    class Index:
        name = 'articles'
        settings = {'number_of_shards': 1, 'number_of_replicas': 0, 'refresh_interval': '5s'}

    class Django:
        model = Article
        related_models = [WebUser, Category]

    def get_queryset(self):
        return super().get_queryset().select_related('category', 'author')

    # 安全处理 author
    def prepare_author_username(self, instance):
        return instance.author.username if instance.author else ""

    # 安全处理 category
    def prepare_category_name(self, instance):
        return instance.category.name if instance.category else ""

    def prepare_views(self, instance):
        return instance.views if instance.views is not None else 0

    def prepare_pub_time(self, instance):
        return instance.pub_time or instance.created_time

    # 安全处理 suggest
    # 提示为: 名称, 种类, 标签名
    def prepare_suggest(self, instance):
        inputs = set()

        if getattr(instance, 'title', None):
            inputs.add(str(instance.title).strip())

        if hasattr(instance, 'category') and instance.category and getattr(instance.category, 'name', None):
            inputs.add(str(instance.category.name).strip())

        # 标签处理（如果你的模型有 tags = models.ManyToManyField(Tag)）
        if hasattr(instance, 'tags'):
            try:
                for tag in instance.tags.all()[:20]:  # 最多20个防爆
                    if tag.name:
                        inputs.add(str(tag.name).strip())
            except:
                pass

        inputs = list(inputs)
        if not inputs:
            inputs = [f"文章_{instance.pk}"]

        return {
            "input": inputs,
            "weight": max(int(instance.views or 0), 1)
        }

    def get_instances_from_related(self, related_instance):
        qs = Article.objects.filter(status='p')
        if isinstance(related_instance, WebUser):
            return qs.filter(author=related_instance)
        if isinstance(related_instance, Category):
            return qs.filter(category=related_instance)

    def should_index_object(self, instance):
        return instance.status == 'p'
