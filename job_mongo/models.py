from django.db import models
from django_mongodb_backend.fields import ObjectIdField
from LGweb import settings

class jobPosition(models.Model):
    id = ObjectIdField(
        primary_key=True,
        db_column='_id',
        editable=False
    )
    # 职位相关
    positionId = models.CharField(max_length=64,)
    positionName = models.CharField(max_length=255)
    positionDetailUrl = models.URLField(max_length=512, null=True, blank=True)
    positionAdvantage = models.TextField(null=True, blank=True)

    # positionLabel = ArrayField(models.CharField(), null=True, blank=True)
    positionLabel = models.JSONField(null=True, blank=True)

    positionType = models.CharField(max_length=255, null=True, blank=True)

    # 薪资相关
    salary = models.CharField(max_length=64)
    salaryMonth = models.CharField(max_length=32, null=True, blank=True)

    # 地理位置
    city = models.CharField(max_length=64)
    district = models.CharField(max_length=64, null=True, blank=True)

    # 要求
    workExperience = models.CharField(max_length=64, null=True, blank=True)
    jobNature = models.CharField(max_length=64, null=True, blank=True)
    education = models.CharField(max_length=64, null=True, blank=True)

    # 公司信息
    companyShortName = models.CharField(max_length=255, null=True, blank=True)
    companyFullName = models.CharField(max_length=255, null=True, blank=True)
    companyLogourl = models.URLField(max_length=512, null=True, blank=True)
    companyUrl = models.URLField(max_length=512, null=True, blank=True)
    companySize = models.CharField(max_length=64, null=True, blank=True)
    companyField = models.CharField(max_length=255, null=True, blank=True)
    companyStage = models.CharField(max_length=255, null=True, blank=True)

    # 时间戳
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        app_label = "job_mongo"
        db_table = "2025-08-06"
        verbose_name = "拉勾网"
        verbose_name_plural = verbose_name
        ordering = ['positionId']

        # 不让 Django 尝试修改表结构
        # managed = False

    def __str__(self):
        return f"{self.positionName} - {self.companyShortName or ''}"

