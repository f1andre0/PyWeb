from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils.timezone import now
from django.urls import reverse
from LGweb.utils import get_current_site
from django.conf import settings


class WebUser(AbstractUser):

    ROLE_UNDEFINED = 'undefined'
    ROLE_STUDENT = 'student'
    ROLE_TEACHER = 'teacher'
    ROLE_CHOICES = (
        (ROLE_STUDENT, '学生'),
        (ROLE_TEACHER, '老师'),
        (ROLE_UNDEFINED, '未定义'),
    )

    nickname = models.CharField('昵称', max_length=100, blank=True)
    creation_time = models.DateTimeField('创建时间', default=now)
    last_modify_time = models.DateTimeField('最后修改日期', default=now)
    source = models.CharField('注册源', max_length=100, blank=True)
    # avatar = models.ImageField("用户头像", upload_to='avatar/', null=True, blank=True)  # 本地存储
    description = models.TextField("个人简介", blank=True)
    currentTitle = models.CharField('当前职位', max_length=100, blank=True)
    avatar = models.URLField("用户头像", max_length=500, blank=True, null=True)  # 图床URL

    role = models.CharField('用户身份', max_length=20, choices=ROLE_CHOICES, default=ROLE_UNDEFINED)

    def __str__(self):
        return self.username or self.email

    # 定义模型实例的“官方”URL
    def get_absolute_url(self):
         return reverse('article:author_detail', kwargs={'author_name': self.username})

    def get_full_url(self):
        site = get_current_site().domain
        scheme = 'https' if not settings.DEBUG else 'http'
        return f"{scheme}://{site}{self.get_absolute_url()}"

    @property
    def is_student(self):
        return self.role == self.ROLE_STUDENT

    @property
    def is_teacher(self):
        return self.role == self.ROLE_TEACHER


    class Meta:
        ordering = ['-id']
        verbose_name = '用户'
        verbose_name_plural = verbose_name
        get_latest_by = 'id'

class Favorite(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    job_id = models.CharField(max_length=50)  # 存MongoDB的 ObjectId 字符串
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user', 'job_id')
        verbose_name = "关注岗位"
        verbose_name_plural = verbose_name

class UserProfile(models.Model):
    GENDER_CHOICES = (('M', '男'), ('F', '女'), ('O', '其他'))
    EDUCATION_CHOICES = (('本科', '本科'), ('硕士', '硕士'), ('博士', '博士'), ('大专', '大专'), ('其他', '其他'))

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='profile'
    )

    full_name = models.CharField("真实姓名", max_length=50)
    gender = models.CharField("性别", max_length=1, choices=GENDER_CHOICES)
    age = models.PositiveIntegerField("年龄", null=True, blank=True)
    city = models.CharField("所在城市", max_length=50, db_index=True)  # 加索引优化地域查询
    phone = models.CharField("联系电话", max_length=20)
    email_contact = models.EmailField("联系邮箱", blank=True)

    current_title = models.CharField("当前职位", max_length=100)
    years_of_experience = models.PositiveIntegerField("工作年限", default=0)
    education_level = models.CharField("最高学历", max_length=20, choices=EDUCATION_CHOICES)

    # 薪资相关
    current_salary = models.DecimalField("当前年薪(万)", max_digits=6, decimal_places=1, null=True)
    expected_salary_min = models.DecimalField("期望最低年薪(万)", max_digits=6, decimal_places=1, null=True)
    expected_salary_max = models.DecimalField("期望最高年薪(万)", max_digits=6, decimal_places=1, null=True)

    target_industries = models.JSONField("目标行业", default=list)  # e.g., ["互联网", "金融"]

    resume_file = models.FileField("简历附件", upload_to='resumes/%Y/%m/', null=True)

    # 简历解析后的结构化数据
    parsed_resume_data = models.JSONField("简历解析数据", default=dict, blank=True)

    # 用户画像标签
    ai_tags = models.JSONField("AI画像标签", default=list, blank=True)

    # 向量嵌入 预留字段
    # 存储用户技能+经历的向量表示，用于计算与JD的余弦相似度
    profile_vector = models.JSONField("画像向量", null=True, blank=True)

    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.full_name} - {self.current_title}"

    def to_dict(self):
        """将对象转换为字典，方便 JSON 响应"""
        return {
            "full_name": self.full_name,
            "gender":self.gender,
            "age": self.age,
            "phone": self.phone,
            "email_contact": self.email_contact,
            "city": self.city,
            "current_title": self.current_title,
            "years_of_experience": self.years_of_experience,
            "education_level": self.education_level,
            "current_salary": self.current_salary,
            "target_industries": self.target_industries,  # JSONField 直接转为 list
            "parsed_resume_data": self.parsed_resume_data,
            "ai_tags": self.ai_tags,
            "expected_salary_min": str(self.expected_salary_min) if self.expected_salary_min else 0,
            "expected_salary_max": str(self.expected_salary_max) if self.expected_salary_max else 0,
            # 获取反向关联的所有工作经历
            "work_experiences": [exp.to_dict() for exp in self.experiences.all()],
            # 获取反向关联的所有项目经历
            "project_experiences": [proj.to_dict() for proj in self.projects.all()]
        }


class WorkExperience(models.Model):
    """
    工作经历：独立表，因为是一对多关系
    """
    profile = models.ForeignKey(UserProfile, related_name='experiences', on_delete=models.CASCADE)
    company_name = models.CharField("公司名称", max_length=100)
    job_title = models.CharField("职位名称", max_length=100)
    start_date = models.DateField("开始时间")
    end_date = models.DateField("结束时间", null=True, blank=True)
    is_current = models.BooleanField("至今", default=False)

    # 工作描述 (用于NLP分析)
    description = models.TextField("工作内容", blank=True)

    # 这一段经历提取出的关键词 (AI提取)
    keywords = models.JSONField("经历关键词", default=list, blank=True)

    def to_dict(self):
        return {
            "id": self.id,  # 前端需要ID来判断是更新还是新增
            "company_name": self.company_name,
            "job_title": self.job_title,
            "start_date": str(self.start_date),
            "end_date": str(self.end_date) if self.end_date else None,
            "is_current": self.is_current,
            "description": self.description,
            "keywords": self.keywords
        }

    class Meta:
        ordering = ['-start_date']



class ProjectExperience(models.Model):
    """
    项目经历：对于技术类岗位非常重要
    """
    profile = models.ForeignKey(UserProfile, related_name='projects', on_delete=models.CASCADE)
    project_name = models.CharField("项目名称", max_length=100)
    role = models.CharField("担任角色", max_length=100)
    description = models.TextField("项目描述")
    tech_stack = models.JSONField("技术栈", default=list)  # e.g. ["Django", "React", "Elasticsearch"]

    def to_dict(self):
        return {
            "id": self.id,
            "project_name": self.project_name,
            "role": self.role,
            "description": self.description,
            "tech_stack": self.tech_stack
        }

    class Meta:
        ordering = ['-id']

class StudentProfile(models.Model):
    # related_name='student_profile' user.student_profile 反向查询
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='student_profile',
        verbose_name="关联用户"
    )

    scode = models.BigIntegerField('对接id', null=True, blank=True)
    student_name = models.CharField("名称", max_length=100,default="游客")
    student_id = models.CharField('学号', max_length=20, unique=True, blank=True, null=True)
    college = models.CharField('学院', max_length=100, blank=True)
    major = models.CharField('专业', max_length=100, blank=True)
    enrollment_year = models.IntegerField('入学年份', null=True, blank=True)

    def __str__(self):
        return f"{self.user.nickname or self.user.username} - 学生信息"

    class Meta:
        verbose_name = '学生档案'
        verbose_name_plural = verbose_name

class TeacherProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='teacher_profile',
        verbose_name="关联用户"
    )

    scode = models.BigIntegerField('对接id', null=True, blank=True)
    teacher_name = models.CharField("名称", max_length=100,default="游客")
    employee_id = models.CharField('工号', max_length=20, unique=True)
    department = models.CharField('所属院系', max_length=100)
    title = models.CharField('职称', max_length=50, blank=True)

    def __str__(self):
        return f"{self.user.nickname or self.user.username} - 教师信息"

    class Meta:
        verbose_name = '教师档案'
        verbose_name_plural = verbose_name
