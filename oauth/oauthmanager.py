import json
import logging
import os
import urllib.parse
from abc import ABCMeta, abstractmethod
import secrets

import requests

from LGweb.utils import cache_decorator
from oauth.models import OAuthUser, OAuthConfig

from .utils import generate_code_verifier, generate_code_challenge, encode_state

logger = logging.getLogger(__name__)


class OAuthAccessTokenException(Exception):
    """
    oauth授权失败异常
    """


class BaseOauthManager(metaclass=ABCMeta):
    """获取用户授权"""
    AUTH_URL = None
    """获取token"""
    TOKEN_URL = None
    """获取用户信息"""
    API_URL = None
    '''icon图标名'''
    ICON_NAME = None

    def __init__(self, access_token=None, openid=None):
        self.access_token = access_token
        self.openid = openid

    @property
    def is_access_token_set(self):
        """检查 access_token 是否已设置"""
        return self.access_token is not None

    @property
    def is_authorized(self):
        """ 判断是否完全“已授权” """
        return self.is_access_token_set and self.access_token is not None and self.openid is not None

    @abstractmethod
    def get_authorization_url(self, request, next='/'):
        """构建并返回 OAuth 授权页面 URL"""
        pass

    @abstractmethod
    def get_access_token_by_code(self, request, code):
        """用授权回调得到的 code 换取 access token"""
        pass

    @abstractmethod
    def get_oauth_userinfo(self):
        """用 token 请求并返回封装的 OAuthUser"""
        pass

    @abstractmethod
    def get_picture(self, metadata):
        """从用户元数据中提取头像 URL 等"""
        pass

    # 。直接调用 requests 并记录响应文本，然后返回响应文本
    def do_get(self, url, params, headers=None):
        rsp = requests.get(url=url, params=params, headers=headers)
        logger.info(rsp.text)
        return rsp.text

    def do_post(self, url, params, headers=None):
        rsp = requests.post(url, params, headers=headers)
        logger.info(rsp.text)
        return rsp.text

    def get_config(self):
        """
        从数据库 OAuthConfig 表中查找对应 type（即 ICON_NAME）的配置，
        用于获取 client_id, client_secret, callback_url 等。
        """
        value = OAuthConfig.objects.filter(type=self.ICON_NAME)
        return value[0] if value else None


class ProxyManagerMixin:
    """
    检查环境变量 HTTP_PROXY，如果存在则设置 self.proxies
    使得需要走代理的环境能直接复用
    """

    def __init__(self, *args, **kwargs):
        if os.environ.get("HTTP_PROXY"):
            self.proxies = {
                "http": os.environ.get("HTTP_PROXY"),
                "https": os.environ.get("HTTP_PROXY")
            }
        else:
            self.proxies = None

    def do_get(self, url, params, headers=None):
        """
        使用 requests.get 发送 GET 请求。
        自动使用上面设置的代理。
        将返回内容打印到日志（logger.info）。
        返回响应文本（rsp.text）
        """
        rsp = requests.get(url=url, params=params, headers=headers, proxies=self.proxies)
        logger.info(rsp.text)
        return rsp.text

    def do_post(self, url, params, headers=None):
        """
        功能类似 do_get，只是发送 POST 请求。
        支持自定义请求头 headers 和表单/JSON 参数 params。
        同样会打印响应文本到日志。
        """
        rsp = requests.post(url, params, headers=headers, proxies=self.proxies)
        logger.info(rsp.text)
        return rsp.text


class GitHubOauthManager(ProxyManagerMixin, BaseOauthManager):
    AUTH_URL = 'https://github.com/login/oauth/authorize'  # 请求用户的GitHub身份
    TOKEN_URL = 'https://github.com/login/oauth/access_token'  # 通过临时code拿到access_token
    API_URL = 'https://api.github.com/user'  # 使用令牌访问API
    ICON_NAME = 'github'

    def __init__(self, access_token=None, openid=None):
        config = self.get_config()

        self.client_id = config.appkey if config else ''
        self.client_secret = config.appsecret if config else ''
        self.callback_url = config.callback_url if config else ''

        super(GitHubOauthManager, self).__init__(
            access_token=access_token,
            openid=openid
        )

    def get_authorization_url(self, request, next='/'):
        """
        构造授权页URL
        """
        code_verifier = generate_code_verifier()
        # 构造 state（包含 next 和防重放 nonce）
        state_data = {
            'next': next,
            'type': 'github',
            'nonce': secrets.token_urlsafe(16)
        }
        state = encode_state(state_data)
        params = {
            'client_id': self.client_id,
            'redirect_uri': self.callback_url,
            'scope': 'user',
            'code_challenge': generate_code_challenge(code_verifier),
            'code_challenge_method': 'S256',
            'state': state
        }

        request.session['oauth_code_verifier'] = code_verifier
        request.session['oauth_state'] = state

        url = self.AUTH_URL + "?" + urllib.parse.urlencode(params)
        return url

    def get_access_token_by_code(self, request, code):
        """发送请求得到access_token"""
        code_verifier = request.session.get('oauth_code_verifier')
        if not code_verifier:
            raise OAuthAccessTokenException("Missing code_verifier in session")

        params = {
            'client_id': self.client_id,
            'client_secret': self.client_secret,
            'code': code,
            'redirect_uri': self.callback_url,
            'code_verifier': code_verifier
        }

        headers = {'Accept': 'application/json'}
        rsp_text = self.do_post(self.TOKEN_URL, params, headers=headers)

        try:
            rsp_json = json.loads(rsp_text)  # 将返回值当作 JSON 解析
        except json.JSONDecodeError:
            raise OAuthAccessTokenException(f"无法解析响应: {rsp_text}")

        if 'access_token' in rsp_json:
            self.access_token = rsp_json['access_token']
            return self.access_token
        else:
            raise OAuthAccessTokenException(rsp_json)

    def get_oauth_userinfo(self):
        """使用TOKEN请求用户信息 , 填充OAuthUser"""
        rsp = self.do_get(self.API_URL, params={}, headers={
            "Authorization": "Bearer " + self.access_token
        })
        try:
            datas = json.loads(rsp)
            user = OAuthUser()
            user.picture = datas['avatar_url']
            user.nickname = datas['name']
            user.openid = datas['id']
            user.type = 'github'
            user.token = self.access_token
            user.metadata = rsp  # 元数据

            # 邮箱应该让用户自行选择绑定, 而不是使用第三方授权信息
            # if 'email' in datas and datas['email']:
            #     user.email = datas['email']
            return user

        except json.JSONDecodeError as e:
            logger.error(f"JSON decode error: {e}")
            logger.error(f"Invalid response from provider: {rsp}")
            return None

        except Exception as e:
            logger.error(e)
            logger.error('github oauth error.rsp:' + rsp)
            return None

    def get_picture(self, metadata):
        datas = json.loads(metadata)
        return datas['avatar_url']


class QQOauthManager(BaseOauthManager):
    AUTH_URL = 'https://graph.qq.com/oauth2.0/authorize'
    TOKEN_URL = 'https://graph.qq.com/oauth2.0/token'
    API_URL = 'https://graph.qq.com/user/get_user_info'
    OPEN_ID_URL = 'https://graph.qq.com/oauth2.0/me'
    ICON_NAME = 'qq'

    def __init__(self, access_token=None, openid=None):
        config = self.get_config()
        self.client_id = config.appkey if config else ''
        self.client_secret = config.appsecret if config else ''
        self.callback_url = config.callback_url if config else ''
        super(
            QQOauthManager, self).__init__(
            access_token=access_token,
            openid=openid
        )

    def get_authorization_url(self, request, next='/'):
        params = {
            'response_type': 'code',
            'client_id': self.client_id,
            'redirect_uri': self.callback_url + '&next_url=' + next,
        }
        url = self.AUTH_URL + "?" + urllib.parse.urlencode(params)
        return url

    def get_access_token_by_code(self, request, code):
        params = {
            'grant_type': 'authorization_code',
            'client_id': self.client_id,
            'client_secret': self.client_secret,
            'code': code,
            'redirect_uri': self.callback_url
        }
        rsp = self.do_get(self.TOKEN_URL, params)
        if rsp:
            d = urllib.parse.parse_qs(rsp)
            if 'access_token' in d:
                token = d['access_token']
                self.access_token = token[0]
                return token
        else:
            raise OAuthAccessTokenException(rsp)

    def get_open_id(self):
        if self.is_access_token_set:
            params = {
                'access_token': self.access_token
            }
            rsp = self.do_get(self.OPEN_ID_URL, params)
            if rsp:
                rsp = rsp.replace(
                    'callback(', '').replace(
                    ')', '').replace(
                    ';', '')
                obj = json.loads(rsp)
                openid = str(obj['openid'])
                self.openid = openid
                return openid

    def get_oauth_userinfo(self):
        openid = self.get_open_id()
        if openid:
            params = {
                'access_token': self.access_token,
                'oauth_consumer_key': self.client_id,
                'openid': self.openid
            }
            rsp = self.do_get(self.API_URL, params)
            logger.info(rsp)
            obj = json.loads(rsp)
            user = OAuthUser()
            user.nickname = obj['nickname']
            user.openid = openid
            user.type = 'qq'
            user.token = self.access_token
            user.metadata = rsp
            if 'email' in obj:
                user.email = obj['email']
            if 'figureurl' in obj:
                user.picture = str(obj['figureurl'])
            return user

    def get_picture(self, metadata):
        datas = json.loads(metadata)
        return str(datas['figureurl'])


@cache_decorator(expiration=100 * 60)  # 6000s
def get_oauth_apps():
    """返回起用了的 manager 实例列表 apps"""
    configs = OAuthConfig.objects.filter(is_enable=True).all()
    if not configs:
        return []
    configtypes = [x.type for x in configs]
    applications = BaseOauthManager.__subclasses__()  # 获取所有直接继承该基类的类
    apps = [x() for x in applications if x().ICON_NAME.lower() in configtypes]
    return apps


def get_manager_by_type(type):
    """
    工厂函数
    得到type对应的manager
    """
    applications = get_oauth_apps()
    if applications:
        finds = list(
            filter(lambda x: x.ICON_NAME.lower() == type.lower(), applications)
        )
        if finds:
            return finds[0]
    return None
