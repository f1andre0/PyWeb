import logging
import django.dispatch
from django.conf import settings
from django.contrib.auth.signals import user_logged_in, user_logged_out
from django.dispatch import receiver
from django.core.mail import EmailMultiAlternatives

from LGweb.utils import is_remote_url, save_user_avatar
from oauth.models import OAuthUser

from comments.models import Comment

from django.db.models.signals import post_save,pre_save
from servermanager.utils import push_comment_notification

logger = logging.getLogger(__name__)

# 自定义信号
oauth_user_login_signal = django.dispatch.Signal(['id'])
send_email_signal = django.dispatch.Signal(['emailto', 'title', 'content'])

@receiver(send_email_signal, dispatch_uid="send_email_signal_handler")
def send_email_signal_handler(sender, **kwargs):
    emailto = kwargs['emailto']
    title = kwargs['title']
    content = kwargs['content']

    msg = EmailMultiAlternatives(
        title,
        content,
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=emailto
    )
    msg.content_subtype = "html"

    from servermanager.models import EmailSendLog
    log = EmailSendLog(title=title, content=content, emailto=','.join(emailto))

    try:
        result = msg.send()
        log.send_result = result > 0
        logger.info(f"Email sent result: {result}")
    except Exception as e:
        logger.error(f"Failed to send email to {emailto}, {e}")
        log.send_result = False

    try:
        log.save()
    except Exception:
        logger.exception("Failed to save EmailSendLog")

@receiver(user_logged_in, dispatch_uid="user_logged_in_callback")
def user_logged_in_callback(sender, request, user, **kwargs):
    logger.info(f"User logged in: {user.email}")


@receiver(user_logged_out, dispatch_uid="user_logged_out_callback")
def user_logged_out_callback(sender, request, user, **kwargs):
    logger.info(f"User logged out: {user}")

@receiver(oauth_user_login_signal, dispatch_uid="oauth_user_login_signal_handler")
def oauth_user_login_signal_handler(sender, **kwargs):
    """
    在用户通过 OAuth 登录后，若头像 URL 不是本站域名，则下载并保存为本地文件
    """
    id = kwargs['id']
    oauthuser = OAuthUser.objects.get(id=id)

    if oauthuser.picture and is_remote_url(oauthuser.picture):
        local_url = save_user_avatar(oauthuser.picture)
        if local_url:
            oauthuser.picture = local_url
            oauthuser.save()


# 在 pre_save 中记录旧值
@receiver(pre_save, sender=Comment)
def record_original_is_able(sender, instance, **kwargs):
    """
    在模型保存前，如果这是一个更新操作（pk存在），
    就从数据库中获取原始的 is_able 值，并存为实例的一个临时属性。
    """
    if instance.pk:  # pk存在，说明是更新，不是新建
        try:
            # 从数据库获取原始对象
            old = sender.objects.only("is_enable").get(pk=instance.pk)
            # 存放旧的is_enable
            instance.__old_is_enable = old.is_enable
        except sender.DoesNotExist:
            # 如果找不到，说明可能是数据迁移等特殊情况，不做处理
            instance.__old_is_enable = None
    else:
        # 新建对象，没有旧值
        instance.__old_is_enable = None


# 在 post_save 中比较并执行逻辑
@receiver(post_save, sender=Comment)
def notify_on_approval(sender, instance, created, **kwargs):
    """
    在模型保存后，检查是否是更新操作，并且 is_able 字段刚被设为 True。
    """
    # 必须是更新操作
    if created:
        return

    # 检查是否有旧值记录
    if not hasattr(instance, '__old_is_enable'):
        return

    # 核心判断：旧值为 False，新值为 True
    if instance.__old_is_enable is False and instance.is_enable is True:
        push_comment_notification(instance)

