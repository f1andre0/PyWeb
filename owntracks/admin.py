from django.contrib import admin
from .models import OwnTrackLog

# Register your models here.


class OwnTrackLogsAdmin(admin.ModelAdmin):
    pass


from LGweb.admin_site import admin_site
admin_site.register(OwnTrackLog, OwnTrackLogsAdmin)