from django.apps import AppConfig


class JobMongoConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'job_mongo'
    verbose_name = '岗位信息'
    verbose_name_plural = verbose_name
