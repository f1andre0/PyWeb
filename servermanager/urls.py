from django.urls import path
from .views import mark_read,get_unread_notifications,markReadBatch

app_name = 'server'

urlpatterns = [
    # 标记通知已读
    path("mark_read/<int:notif_id>/", mark_read, name="mark_read"),

    path("api/unread/", get_unread_notifications,name="get_unread_notifications"),

    path("markReadBatch/", markReadBatch,name="markReadBatch"),
]