from django.contrib import admin
from .models import jobPosition
from LGweb.admin_site import admin_site


@admin.register(jobPosition,site=admin_site)
class JobAdmin(admin.ModelAdmin):
    list_display = 'positionId','positionName','salary','city'
    exclude =[]

