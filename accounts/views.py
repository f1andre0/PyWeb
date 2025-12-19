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
    success_url = '/interface'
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
