from django.shortcuts import render
from django.contrib.auth.decorators import login_required

@login_required
def chat(request, room_name):
    # 定义可用的公共频道列表 (实际项目中可以从数据库模型获取)
    # 这里的 'slug' 用于 URL，'name' 用于显示
    available_rooms = [
        {'slug': 'global', 'name': '全员大厅', 'icon': 'fa-globe'},
        {'slug': 'dev', 'name': '技术研发部', 'icon': 'fa-code'},
        {'slug': 'product', 'name': '产品经理交流', 'icon': 'fa-lightbulb'},
        {'slug': 'design', 'name': 'UI/UX 设计', 'icon': 'fa-palette'},
        {'slug': 'interview', 'name': '模拟面试室', 'icon': 'fa-user-tie'},
    ]

    return render(request, 'chat/chat.html', {
        'room_name': room_name,
        'room_list': available_rooms, # 关键：把房间列表传给前端
        'user': request.user
    })
