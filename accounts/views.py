from django.shortcuts import render, get_object_or_404, redirect
import logging
from django.conf import settings
from django.http import HttpResponseRedirect, HttpResponseForbidden
from django.contrib.auth import get_user_model
import json
from django.views import View

from django.http import JsonResponse
from django.contrib import auth
from django.contrib.auth import logout
from django.utils.http import url_has_allowed_host_and_scheme
from django.urls import reverse

from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_POST
from django.contrib.auth.decorators import login_required

from django.views.generic import FormView, RedirectView

from .forms import RegisterForm, ForgetPasswordForm, ForgetPasswordCodeForm
from django.contrib.auth.forms import AuthenticationForm

from LGweb.utils import send_email, get_sha256, generate_code,get_current_site
from .utils import set_code,send_verify_email

logger = logging.getLogger(__name__)


def homePage(request):
    # if request.user.is_authenticated:
    #     return redirect("account:interface")
    return render(request, "account/homePage.html")


class LoginView(FormView):
    form_class = AuthenticationForm
    template_name = 'account/login.html'
    success_url = '/interface/'
    redirect_field_name = 'next'
    login_ttl = 30 * 24 * 3600  # 30天

    def get_redirect_url(self):
        """安全获取重定向 URL"""
        redirect_to = self.request.POST.get(self.redirect_field_name) or self.success_url
        if url_has_allowed_host_and_scheme(
                url=redirect_to,
                allowed_hosts={*settings.ALLOWED_HOSTS},
                require_https=self.request.is_secure()
        ):
            return redirect_to
        return self.success_url

    def form_valid(self, form):
        user = form.get_user()
        auth.login(self.request, user)

        # 处理“记住我”
        if self.request.POST.get("remember"):
            self.request.session.set_expiry(self.login_ttl)
        else:
            self.request.session.set_expiry(0)  # 关闭浏览器即失效

        redirect_to = self.get_redirect_url()
        logger.info(f"User {user.username} login success, redirect_to={redirect_to}")

        return JsonResponse({
            "code": 0,
            "msg": "登录成功",
            "redirect": redirect_to
        })

    def form_invalid(self, form):
        errors = form.errors.get_json_data()
        return JsonResponse({
            "code": 1,
            "msg": "用户名或密码错误",
            "errors": errors
        }, status=400)


    def post(self, request, *args, **kwargs):
        """确保只处理 POST"""
        return super().post(request, *args, **kwargs)


class LogoutView(RedirectView):
    url = '/'

    # 确保浏览器不缓存登出页面，避免用户按返回键时还能看到敏感信息
    @method_decorator(never_cache)
    def dispatch(self, request, *args, **kwargs):
        """处理 GET/POST 等 HTTP 请求，调用父类的 dispatch。"""
        return super(LogoutView, self).dispatch(request, *args, **kwargs)

    def get(self, request, *args, **kwargs):
        """清空用户的 session，实现登出 ,调用 RedirectView 的 GET 方法，最终跳转到 /login/"""
        logout(request)
        return super(LogoutView, self).get(request, *args, **kwargs)


@method_decorator(csrf_protect, name='dispatch')
class RegisterView(FormView):
    """
    注册成功时, 构造验证结果连接进行跳转, 等待客户邮箱验证
    签名构造没有进行时效限制, 后期进行调整
    """
    form_class = RegisterForm
    template_name = 'account/register.html'

    def form_valid(self, form):
        user = form.save(commit=False)
        user.is_active = False
        user.source = 'Register'
        user.save()

        # 构造验证链接
        site = get_current_site().domain
        if settings.DEBUG:
                site = '127.0.0.1:8000'

        sign = get_sha256(get_sha256(settings.SECRET_KEY + str(user.id)))
        validation_url = f"http://{site}{reverse('account:result')}?type=validation&id={user.id}&sign={sign}"

        send_email(
            emailto=[user.email],
            title='验证您的电子邮箱',
            content=f'<p>请点击链接验证：</p><a href="{validation_url}">{validation_url}</a>'
        )

        redirect_url = reverse('account:result') + f'?type=register&id={user.id}'

        # 异步和同步两种返回方式
        if self.request.headers.get('x-requested-with') == 'XMLHttpRequest':
            return JsonResponse({'status': 'ok', 'redirect_url': redirect_url})
        return redirect(redirect_url)

    def form_invalid(self, form):
        return JsonResponse({
            'status': 'error',
            'errors': form.errors.get_json_data()
        }, status=400)


def account_result(request):
    """
    通过Type参数来判断用户是否完成邮箱验证
    """
    action = request.GET.get('type')
    user_id = request.GET.get('id')

    if not action or not user_id:
        return redirect('/')

    user = get_object_or_404(get_user_model(), id=user_id)

    logger.info("Account result action: %s for user ID: %s", action, user_id)

    if action == 'register':
        title = '注册成功'
        content = '''
        恭喜您注册成功！一封验证邮件已发送至您的邮箱，请点击邮件中的链接完成验证后登录本站。
        '''
        return render(request, 'account/result.html', {
            'title': title,
            'content': content
        })

    elif action == 'validation':
        if user.is_active:
            return render(request, 'account/result.html', {
                'title': '已验证',
                'content' : '您的账户在过去已完成验证, 可以直接登录网站'
            })
        c_sign = get_sha256(get_sha256(settings.SECRET_KEY + str(user.id)))
        sign = request.GET.get('sign')
        if sign != c_sign:
            return HttpResponseForbidden()

        user.is_active = True
        user.save(update_fields=['is_active'])

        content = '''
            恭喜您已经成功的完成邮箱验证，您现在可以使用您的账号来登录本站。
        '''
        title = '验证成功'
        return render(request, 'account/result.html', {
            'title': title,
            'content': content
        })
    else:
        return redirect('/')


@require_POST
@csrf_protect
def forget_password_api(request):
    """
    接收 AJAX 请求，使用 ForgetPasswordForm 验证并重置密码。
    """
    # 从Json或者表单中得到数据
    try:
        data = json.loads(request.body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        data = request.POST

    form = ForgetPasswordForm(data)

    if form.is_valid():
        email = form.cleaned_data['email']
        new_password = form.cleaned_data['new_password2']

        # 获取用户对象，推荐在 clean_email 缓存
        user = getattr(form, 'user', None)
        if not user:
            user = get_user_model().objects.get(email=email)

        user.set_password(new_password)
        user.save()

        return JsonResponse({
            'status': 'ok',
            'message': '密码重置成功！',
            'redirect_url': '/login/'
        })

    else:
        # 字段级错误
        errors = {field.name: [str(err) for err in field.errors] for field in form}

        return JsonResponse({
            'status': 'error',
            'message': '输入有误，请检查表单。',
            'errors': errors
        }, status=400)

@method_decorator(csrf_protect, name='dispatch')
class ForgetPasswordEmailCode(View):
    """
    发送验证码接口
    """
    def post(self, request):
        content_type = request.META.get('CONTENT_TYPE', '')

        # 验证当前是Json传输还是表单
        if 'application/json' in content_type:
            try:
                data = json.loads(request.body)
            except (ValueError, TypeError):
                return JsonResponse({'status': 'error', 'message': '无效的 JSON 数据'}, status=400)
        else:
            data = request.POST

        # 数据验证
        form = ForgetPasswordCodeForm(data)
        if form.is_valid():
            email = form.cleaned_data['email']
            code = generate_code()
            send_verify_email(email, code)
            set_code(email, code)  # 可加过期时间，例如 utils.set_code(email, code, expire=300)

            return JsonResponse({
                'status': 'ok',
                'message': '验证码已发送，请查收邮箱。'
            })
        else:
            # 提取字段级错误
            errors = {
                field: [str(err) for err in error_list]
                for field, error_list in form.errors.items()
            }
            first_error = next(iter(errors.values()))[0] if errors else '表单验证失败'

            return JsonResponse({
                'status': 'error',
                'message': first_error,
                'errors': errors
            }, status=400)

@login_required
def interface(request):
    return render(request,"interfaces/interface.html")

from django.db import transaction
from django.contrib.auth.mixins import LoginRequiredMixin
from .models import UserProfile, WorkExperience, ProjectExperience

class UserProfileAPI(LoginRequiredMixin, View):

    def get(self, request):
        """获取用户画像数据"""
        try:
            profile = request.user.profile
            return JsonResponse({"status": "success", "data": profile.to_dict()})
        except UserProfile.DoesNotExist:
            return JsonResponse({"status": "error", "message": "Profile not found"}, status=404)

    def post(self, request):
        """接收 JSON 更新画像"""
        try:
            data = json.loads(request.body)
            user = request.user

            # 使用原子事务，确保主表和子表要么都成功，要么都失败
            with transaction.atomic():
                # 更新或创建主 UserProfile
                profile, created = UserProfile.objects.update_or_create(
                    user=user,
                    defaults={
                        "full_name": data.get("full_name"),
                        "city": data.get("city"),
                        "current_title": data.get("current_title"),
                        "years_of_experience": data.get("years_of_experience", 0),
                        "education_level": data.get("education_level"),
                        "age":data.get("age"),
                        "phone": data.get("phone"),
                        "current_salary": data.get("current_salary"),
                        "email_contact":data.get("email_contact"),
                        "expected_salary_min": data.get("expected_salary_min"),
                        "expected_salary_max": data.get("expected_salary_max"),
                        # JSONField 直接存 List
                        "target_industries": data.get("target_industries", []),
                        "parsed_resume_data": data.get("parsed_resume_data", {}),
                        "ai_tags": data.get("ai_tags", [])
                    }
                )

                # 处理工作经历 (一对多关系的难点)
                # 策略：前端传来的 list 中，如果有 ID 则更新，没 ID 则创建。
                # 那些数据库里有但前端没传 ID 的，说明被用户删除了

                incoming_exps = data.get("work_experiences", [])
                incoming_ids = [item.get('id') for item in incoming_exps if item.get('id')]

                # 删除：数据库里有，但这次提交没带 ID 的
                profile.experiences.exclude(id__in=incoming_ids).delete()

                # 新增或更新
                for exp_data in incoming_exps:
                    WorkExperience.objects.update_or_create(
                        id=exp_data.get('id'),  # 如果 ID 为 None，会创建新记录
                        profile=profile,
                        defaults={
                            "company_name": exp_data.get("company_name"),
                            "job_title": exp_data.get("job_title"),
                            "start_date": exp_data.get("start_date"),
                            "end_date": exp_data.get("end_date") or None,  # 处理空字符串
                            "is_current": exp_data.get("is_current", False),
                            "description": exp_data.get("description", ""),
                            "keywords": exp_data.get("keywords", [])
                        }
                    )

                # 处理项目经历 (逻辑同上)
                incoming_projs = data.get("project_experiences", [])
                proj_ids = [item.get('id') for item in incoming_projs if item.get('id')]
                profile.projects.exclude(id__in=proj_ids).delete()

                for proj_data in incoming_projs:
                    ProjectExperience.objects.update_or_create(
                        id=proj_data.get('id'),
                        profile=profile,
                        defaults={
                            "project_name": proj_data.get("project_name"),
                            "role": proj_data.get("role"),
                            "description": proj_data.get("description"),
                            "tech_stack": proj_data.get("tech_stack", [])
                        }
                    )

            return JsonResponse({"status": "success", "message": "Profile saved"})

        except Exception as e:
            return JsonResponse({"status": "error", "message": str(e)}, status=400)

@login_required
def vocationProfile(request):
    return render(request,'account/vocationProfile.html')

@login_required
def changePassword(request):
    return render(request,'account/changePassword.html')

from django.contrib.auth import update_session_auth_hash

class PasswordChangeAPI(LoginRequiredMixin, View):
    def post(self, request):
        try:
            data = json.loads(request.body)
            old_password = data.get('old_password')
            new_password = data.get('new_password')

            user = request.user

            # 验证旧密码
            if not user.check_password(old_password):
                return JsonResponse({"status": "error", "message": "当前旧密码输入错误"}, status=400)

            # 设置新密码
            user.set_password(new_password)
            user.save()

            # 更新 Session，防止用户被登出
            update_session_auth_hash(request, user)

            return JsonResponse({"status": "success", "message": "密码修改成功"})

        except Exception as e:
            return JsonResponse({"status": "error", "message": str(e)}, status=500)


class PersonalInfoView(LoginRequiredMixin, View):
    template_name = 'account/personalInfo.html'

    def get(self, request):
        return render(request, self.template_name)

import os
import uuid
from django.utils.timezone import now

# 本地存储版本
# class UserInfoUpdateAPI(LoginRequiredMixin, View):
#     def post(self, request):
#         try:
#             user = request.user
#             nickname = request.POST.get('full_name')
#             current_title = request.POST.get('current_title')
#             description = request.POST.get('description')
#
#             if nickname is not None: user.nickname = nickname
#             if current_title is not None: user.currentTitle = current_title
#             if description is not None: user.description = description
#
#             avatar_file = request.FILES.get('avatar')
#
#             if avatar_file:
#                 # 大小校验 (例如限制 2MB)
#                 # 2MB = 2 * 1024 * 1024 bytes
#                 if avatar_file.size > 2 * 1024 * 1024:
#                     return JsonResponse({"status": "error", "message": "上传失败：图片大小不能超过 2MB"}, status=400)
#
#                 # 格式校验 (白名单机制)
#                 allowed_extensions = ['.jpg', '.jpeg', '.png', '.gif', '.webp']
#                 # 获取后缀名 (例如 .jpg)
#                 ext = os.path.splitext(avatar_file.name)[1].lower()
#
#                 if ext not in allowed_extensions:
#                     return JsonResponse({"status": "error", "message": "上传失败：不支持的文件格式"}, status=400)
#
#                 # 重命名
#                 new_filename = f"{uuid.uuid4().hex}{ext}"
#
#                 # 修改 Django 文件对象的 name 属性，Django 保存时会用这个名字
#                 avatar_file.name = new_filename
#
#                 # 清理旧头像
#                 # 如果用户当前已经有头像，且文件存在于磁盘上，则删除它
#                 if user.avatar and hasattr(user.avatar, 'path') and os.path.exists(user.avatar.path):
#                     try:
#                         os.remove(user.avatar.path)
#                     except Exception:
#                         pass  # 删除旧文件失败不影响新文件上传，记录日志即可
#
#                 user.avatar = avatar_file
#
#             user.last_modify_time = now()
#             user.save()
#
#             return JsonResponse({"status": "success", "message": "个人资料已更新"})
#
#         except Exception as e:
#             # 生产环境建议记录日志: logger.error(str(e))
#             return JsonResponse({"status": "error", "message": "系统错误，请稍后再试"}, status=500)


import requests
# picgo图床版本
class UserInfoUpdateAPI(LoginRequiredMixin, View):

    def upload_via_local_picgo(self, file_obj):
        """
        通过本地 PicGo Server 36677 上传
        """
        # 定义临时文件保存路径 (PicGo 需要绝对路径)
        # 确保项目根目录下有 tmp 文件夹
        tmp_dir = os.path.join(settings.BASE_DIR, 'media/tmp')
        if not os.path.exists(tmp_dir):
            os.makedirs(tmp_dir)

        # 获取文件后缀
        ext = os.path.splitext(file_obj.name)[1]
        # 生成临时文件名
        temp_filename = f"{uuid.uuid4().hex}{ext}"
        temp_file_path = os.path.join(tmp_dir, temp_filename)

        try:
            # 将上传的文件写入本地临时目录
            with open(temp_file_path, 'wb+') as destination:
                for chunk in file_obj.chunks():
                    destination.write(chunk)

            # 调用 PicGo Server 接口
            picgo_url = "http://127.0.0.1:36677/upload"
            payload = {
                "list": [temp_file_path]
            }
            # 发送请求
            resp = requests.post(picgo_url, json=payload, timeout=30)
            res_json = resp.json()

            # 解析结果
            if res_json.get('success'):
                # 返回第一张图的 URL
                return res_json['result'][0]
            else:
                print(f"PicGo Error: {res_json}")
                return None

        except requests.exceptions.ConnectionError:
            print("错误: 无法连接到 PicGo Server，请检查 PicGo 是否开启了 Server (端口36677)")
            return None
        except Exception as e:
            print(f"上传异常: {e}")
            return None
        finally:
            # 清理临时文件
            if os.path.exists(temp_file_path):
                os.remove(temp_file_path)

    def post(self, request):
        try:
            user = request.user

            nickname = request.POST.get('full_name')
            current_title = request.POST.get('current_title')
            description = request.POST.get('description')

            if nickname is not None: user.nickname = nickname
            if current_title is not None: user.currentTitle = current_title
            if description is not None: user.description = description

            # 头像处理
            avatar_file = request.FILES.get('avatar')

            if avatar_file:
                # 基础大小校验 (2MB)
                if avatar_file.size > 2 * 1024 * 1024:
                    return JsonResponse({"status": "error", "message": "图片大小不能超过 2MB"}, status=400)

                # 调用本地 PicGo 上传
                image_url = self.upload_via_local_picgo(avatar_file)

                if image_url:
                    user.avatar = image_url
                else:
                    return JsonResponse({
                        "status": "error",
                        "message": "PicGo 上传失败，请确保本地 PicGo 软件已打开并开启 Server"
                    }, status=502)

            user.last_modify_time = now()
            user.save()

            return JsonResponse({"status": "success", "message": "个人资料已更新"})

        except Exception as e:
            return JsonResponse({"status": "error", "message": str(e)}, status=500)