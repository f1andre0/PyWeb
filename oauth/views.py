import logging
from urllib.parse import urlparse

from django.conf import settings
from django.shortcuts import redirect,render,get_object_or_404
from django.utils import timezone
from django.db import transaction,IntegrityError
from django.contrib.auth import get_user_model,login
from django.urls import reverse
from django.views.generic import FormView
from django.http import JsonResponse


from django.http import HttpResponseForbidden
from django.core.exceptions import ObjectDoesNotExist

from LGweb.signals import oauth_user_login_signal

from LGweb.utils import get_current_site
from .models import OAuthUser
from oauth.forms import RequireEmailForm
from LGweb.utils import send_email, get_sha256
from .utils import decode_state
from .oauthmanager import get_manager_by_type, OAuthAccessTokenException

logger = logging.getLogger(__name__)

def get_redirecturl(request):
    """
    第三方验证成功后的跳转页安全检查
    """
    nexturl = request.GET.get('next')
    # 禁止跳转到登录页（防循环）
    if not nexturl or nexturl.strip().lstrip('/') in ('login', 'login/'):
        return '/'
    # 解析 URL
    parsed = urlparse(nexturl)
    # 允许相对路径
    if not parsed.netloc:
        return nexturl
    # 校验域名是否为当前站点
    allowed_host = request.get_host()  # 自动包含端口（如 localhost:8000）
    if parsed.netloc == allowed_host:
        return nexturl
    # 可选：支持多个合法域名（如 www 和非 www）
    # if parsed.netloc in {allowed_host, f"www.{allowed_host}", ...}:
    logger.warning(f"非法重定向URL: {nexturl} (host: {parsed.netloc})")
    return '/'

def oauthlogin(request):
    """
    第三方登录初始化操作
    由前端页面发起(携带type,next) ->根据 type 获取对应 OAuth 管理器 → 调用 get_authorization_url(nexturl) → 重定向到第三方授权页
    """
    type = request.GET.get('type', None)

    if not type:
        return redirect('/login/')
    manager = get_manager_by_type(type)
    if not manager:
        logger.warning(f"未找到 OAuth 管理器，type={type},oauthlogin阶段")
        return redirect('/login/')

    nexturl = get_redirecturl(request)
    authorizeurl = manager.get_authorization_url(request,nexturl)

    # 如果是 AJAX 请求，返回 JSON
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({'authorize_url': authorizeurl})

    return redirect(authorizeurl)


def authorize(request):
    """
    第三方登录回调逻辑处理
    获取 code → 通过管理器换取 access_token → 获取 OAuthUser 信息 → 绑定或创建本地用户 → 登录 → 重定向
    """
    # === 1. 基础参数校验 ===
    state_param = request.GET.get('state')
    state_data = decode_state(state_param)

    type = state_data.get('type')

    print('authorize:type', type)

    request.session.pop('oauth_type', None)

    if not type:
        logger.warning("Missing 'type' in OAuth callback")
        return redirect('/login/')

    manager = get_manager_by_type(type)
    if not manager:
        logger.warning(f"OAuth manager not found for type: {type}")
        return redirect('/login/')

    # 验证state
    state = request.GET.get('state')
    expected_state = request.session.get('oauth_state')
    if state != expected_state:
        logger.warning("State mismatch! Possible OAuth CSRF attack.")
        return redirect('/login/')

    request.session.pop('oauth_state', None)

    state = decode_state(state)
    nexturl = state.get('next', '/')

    request.session.pop('oauth_next', None)

    # 尝试得到access_token
    code = request.GET.get('code', None)
    if not code:
        logger.warning("Missing 'code' in OAuth callback")
        return redirect('/')

    try:
        # 尝试获取 access token
        rsp = manager.get_access_token_by_code(request, code)
        request.session.pop('oauth_code_verifier', None)

    except OAuthAccessTokenException as e:
        # OAuth 返回错误
        logger.warning("获取 OAuth token 失败: " + str(e))
        return redirect('/')

    except Exception as e:
        # 其他未知错误
        logger.error("未知异常: " + str(e))
        return redirect('/')

    # rsp 此时一定是正常的 access_token 数据
    logger.info("成功获取 access_token: %s", rsp)

    # 从第三方中提取用户授权信息 返回临时OauthUser对象
    oauth_user_info = manager.get_oauth_userinfo()
    if not oauth_user_info:
        logger.error("Failed to fetch user info from OAuth provider")
        return redirect('/')

    # 如果用户没有nickname 补全 nickname
    if not oauth_user_info.nickname or not oauth_user_info.nickname.strip():
        oauth_user_info.nickname = "OauthUser" + timezone.now().strftime('%Y%m%d%H%M%S%f')[:18]

    # 从数据库中提取该由第三方信息对应的OauthUser对象, 如果是首次授权, 创建OauthUser对象
    try:
        oauth_user = OAuthUser.objects.get(type=type, openid=oauth_user_info.openid)
        # 更新资料（允许使用第三方数据修改头像/昵称）
        if not oauth_user.nickname:
            oauth_user.nickname = oauth_user_info.nickname
        if not oauth_user.picture:
            oauth_user.picture = oauth_user_info.picture
        oauth_user.metadata = oauth_user_info.metadata

        if type != 'facebook':  # Facebook token 太长，不存
            oauth_user.token = manager.access_token
        is_new_oauth_user = False

    except ObjectDoesNotExist:
        oauth_user = OAuthUser(
            type=type,
            openid=oauth_user_info.openid,
            nickname=oauth_user_info.nickname,
            picture=oauth_user_info.picture,
            email=oauth_user_info.email,
            metadata=oauth_user_info.metadata,
        )

        if type != 'facebook':
            oauth_user.token = manager.access_token
        is_new_oauth_user = True

    # 绑定本地用户
    local_user = None

    if oauth_user.author:
        # 已绑定本地用户 → 直接登录
        local_user = oauth_user.author

        with transaction.atomic():
            # 根据第三方授权信息更新老用户信息
            if not is_new_oauth_user:
                oauth_user.save(update_fields=['metadata', 'token'])

            # 登录信号, 准备存储第三方头像连接于本地
            oauth_user_login_signal.send(sender=authorize, id=oauth_user.id)
            login(request, local_user)

        return redirect(nexturl)

    else:
        # 未绑定 → 保存 oauth_user（确保有 ID），跳转到绑定/补填页面
        # 同时兼顾, 曾授权但为绑定, 和新授权用户
        if is_new_oauth_user:
            oauth_user.save()
        else:
            oauth_user.save(update_fields=['nickname', 'picture', 'metadata', 'token'])

        # 跳转到绑定页面（用户可输入邮箱、注册或登录已有账号）
        return redirect(reverse('oauth:require_email', kwargs={'oauthid': oauth_user.id}))

def emailconfirm(request, id, sign):
    """
    校验 sign 是否正确 → 绑定邮箱 → 登录 → 发送确认邮件
    """
    expected_sign = get_sha256(settings.SECRET_KEY + str(id) + settings.SECRET_KEY).upper()
    if not sign or sign.upper() != expected_sign:
        return HttpResponseForbidden("非法请求")

    oauthuser = get_object_or_404(OAuthUser, pk=id)

    # 2. 事务绑定用户
    with transaction.atomic():
        UserModel = get_user_model()
        if oauthuser.author:
            # 已绑定本地用户
            author = UserModel.objects.select_for_update().get(pk=oauthuser.author_id)
        else:
            # 尝试获取或创建本地用户
            try:
                author, created = UserModel.objects.get_or_create(email=oauthuser.email)
            except IntegrityError:
                # 处理极端 race condition
                author = UserModel.objects.get(email=oauthuser.email)
                created = False

            if created:
                author.source = 'emailconfirm'
                username_base = oauthuser.nickname.strip() if oauthuser.nickname.strip() else "OauthUser"
                # 限制 username 最大长度为 30
                author.username = (username_base + timezone.now().strftime('%y%m%d%H%M%S'))[:30]
                author.save()

        # 绑定 OAuthUser
        oauthuser.author = author
        oauthuser.save()

    oauth_user_login_signal.send(
        sender=emailconfirm.__class__,
        id=oauthuser.id)

    login(request, author)

    # 构建欢迎邮件的内容
    site = 'http://' + get_current_site().domain
    content = ('''
    <p>恭喜，您已成功绑定您的电子邮件地址。您可以使用 %(oauthuser_type)s 直接登录本网站而无需密码。</p>
    欢迎继续关注本网站，网站地址为 <a href="%(site)s" rel="bookmark">%(site)s</a>
    再次感谢您的支持！
    <br />
    如果上方链接无法打开，请将此链接复制到浏览器中：%(site)s
    ''') % {'oauthuser_type': oauthuser.type, 'site': site}

    send_email(emailto=[oauthuser.email, ], title=('完成绑定'), content=content)

    url = reverse('oauth:bindsuccess', kwargs={
        'oauthid': id
    })

    url = url + '?type=success'

    return redirect(url)


class RequireEmailView(FormView):
    """
    如果 OAuthUser 没有邮箱，用户输入邮箱 → 保存 → 发送验证邮件 → 重定向到 bindsuccess
    """
    form_class = RequireEmailForm
    template_name = 'oauth/require_email.html'

    def get(self, request, *args, **kwargs):
        oauthid = self.kwargs['oauthid']
        oauthuser = get_object_or_404(OAuthUser, pk=oauthid)

        if oauthuser.email:
            # 用户已填写邮箱，但尚未认证！不能跳转到需要登录的页面！
            # 应该显示“请查收邮件”页面，或直接重定向到 bindsuccess?type=email
            url = reverse('oauth:bindsuccess', kwargs={'oauthid': oauthid})
            url += '?type=email'
            return redirect(url)

        return super().get(request, *args, **kwargs)

    def get_initial(self):
        oauthid = self.kwargs['oauthid']
        return {
            'oauthid': oauthid
        }

    def get_context_data(self, **kwargs):
        oauthid = self.kwargs['oauthid']
        oauthuser = get_object_or_404(OAuthUser, pk=oauthid)
        # 传值给模板使用
        if oauthuser.picture:
            kwargs['picture'] = oauthuser.picture
        kwargs['oauthid'] = oauthid
        return super(RequireEmailView, self).get_context_data(**kwargs)

    def form_valid(self, form):

        email = form.cleaned_data['email']
        oauthid = form.cleaned_data['oauthid']

        oauthuser = get_object_or_404(OAuthUser, pk=oauthid)

        oauthuser.email = email

        oauthuser.save()

        sign = get_sha256(settings.SECRET_KEY +str(oauthuser.id) + settings.SECRET_KEY)
        site = get_current_site().domain
        if settings.DEBUG:
            site = '127.0.0.1:8000'

        path = reverse('oauth:email_confirm', kwargs={
            'id': oauthid,
            'sign': sign
        })

        url = "http://{site}{path}".format(site=site, path=path)

        content = ("""
               <p>您尚未完成邮箱绑定,请点击下方连接绑定你的邮箱</p>

                 <a href="%(url)s" rel="bookmark">%(url)s</a>

                 感谢您的操作!
                 <br />
                 如果上方的链接无法跳转 , 请复制下面的链接到你的浏览器打开.
                  <br />
                 %(url)s
                """
        ) % {'url': url}

        send_email(emailto=[email, ], title=('绑定邮箱'), content=content)

        url = reverse('oauth:bindsuccess', kwargs={'oauthid': oauthid})
        url = url + '?type=email'

        if self.request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({
                'success': True,
                'redirect_url': url
            })
        else:
            return redirect(url)

    def form_invalid(self, form):
        if self.request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            # 返回字段级错误
            errors = {field: error.get_json_data() for field, error in form.errors.items()}
            return JsonResponse({
                'success': False,
                'errors': errors
            }, status=400)
        else:
            return super().form_invalid(form)


def bindsuccess(request, oauthid):
    type = request.GET.get('type', None)
    oauthuser = get_object_or_404(OAuthUser, pk=oauthid)

    if type == 'email':
        title = ('邮箱绑定')
        content = (
            '恭喜!您离绑定完成只有一步之遥 '
            '请您登陆邮箱完成最后的绑定, 感谢')
    else:
        title = ('绑定成功')
        content = (
            "恭喜你成功绑定了你的邮件地址. 现在你可以使用%(oauthuser_type)s账户"
            " 来直接登录网站" % {
                'oauthuser_type': oauthuser.type})

    return render(request, 'oauth/bindsuccess.html', {
        'title': title,
        'content': content,
    })
