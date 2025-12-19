from django.contrib import admin
from .models import ModelProvider,ApiKey
from LGweb.admin_site import admin_site

@admin.register(ApiKey,site=admin_site)
class ApiKeyAdmin(admin.ModelAdmin):
    pass

@admin.register(ModelProvider,site=admin_site)
class ModelProviderAdmin(admin.ModelAdmin):
    pass

