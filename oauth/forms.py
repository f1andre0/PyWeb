from django.contrib.auth.forms import forms
from django.contrib.auth import get_user_model

User = get_user_model()


class RequireEmailForm(forms.Form):
    email = forms.EmailField(label="电子邮箱")
    oauthid = forms.IntegerField(widget=forms.HiddenInput)

    def clean_email(self):
        """
        验证邮箱合法性与唯一性，只负责检查，不做绑定或创建。
        """
        email = self.cleaned_data.get('email', '').strip().lower()
        oauthid = self.cleaned_data.get('oauthid')

        from oauth.models import OAuthUser
        from django.contrib.auth import get_user_model
        User = get_user_model()

        # 检查是否有其他 OAuthUser 已绑定该邮箱
        qs = OAuthUser.objects.filter(email=email, author__isnull=False)
        if oauthid:
            qs = qs.exclude(pk=oauthid)
        if qs.exists():
            raise forms.ValidationError("该邮箱已绑定到其他第三方账户。")

        # 检查是否已有 User
        if User.objects.filter(email=email).exists():
            # 这里不做任何操作，只验证存在性
            pass

        return email

    def clean(self):
        """
        全局校验逻辑，只负责检查 oauthid 是否有效
        """
        cleaned_data = super().clean()
        oauthid = cleaned_data.get('oauthid')

        if not oauthid:
            raise forms.ValidationError("无效的 OAuth 用户。")

        from oauth.models import OAuthUser
        if not OAuthUser.objects.filter(pk=oauthid).exists():
            raise forms.ValidationError("无效的 OAuth 用户。")

        return cleaned_data

