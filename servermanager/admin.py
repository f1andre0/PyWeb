from django.contrib import admin
from .models import EmailSendLog, Notification


class EmailSendLogAdmin(admin.ModelAdmin):
    list_display = ('title', 'emailto', 'send_result', 'creation_time')
    readonly_fields = (
        'title',
        'emailto',
        'send_result',
        'creation_time',
        'content')

    def has_add_permission(self, request):
        return False
# Register your models here.

from LGweb.admin_site import admin_site
@admin.register(Notification,site=admin_site)
class notificationAdmin(admin.ModelAdmin):
     list_display= ('title', 'notif_type','user' ,'pushed', 'is_read', 'created_at')
     list_display_links = ('title','notif_type')


from LGweb.admin_site import admin_site
admin_site.register(EmailSendLog, EmailSendLogAdmin)
# admin_site.register(Notification, notificationAdmin)
