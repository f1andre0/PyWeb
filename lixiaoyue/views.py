from django.shortcuts import render
import requests
import json
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from accounts.utils import student_required,teacher_required
from django.views.decorators.http import require_GET
from datetime import datetime
from .utils import *


from accounts.models import StudentProfile,TeacherProfile

base_url = 'http://47.108.238.135:8080/'

@teacher_required
def courseCreate(request):
    user = request.user
    try:
        # 提取当前教师在第三方系统中的唯一标识 (scode)
        scode = user.teacher_profile.scode

        # 解析前端传来的数据
        data = json.loads(request.body)
        course_name = data.get('courseName')
        status = data.get('status', 1)

        # 基础参数校验
        if not course_name or str(course_name).strip() == '':
            return JsonResponse({'code': 400, 'msg': '课程名称不能为空'}, status=400)

        # 组装第三方 API 载荷
        api = 'api/course/create'
        url = base_url + api
        api_payload = {
            'courseName': course_name,
            'dutyUserId': scode,
            'status': status,
        }

        # 发送请求给第三方系统
        response = requests.post(url, json=api_payload, timeout=10)
        response.raise_for_status()

        #解析第三方返回的 JSON
        result = response.json()

        # 判断第三方接口业务是否成功 (根据你提供的示例，code: 0 代表成功)
        if result.get('code') == 200:
            return JsonResponse({
                'code': 0,
                'msg': '课程创建成功',
                'data': result.get('data')
            })
        else:
            # 第三方系统返回了业务错误（例如：课程名重复）
            return JsonResponse({
                'code': result.get('code', 400),
                'msg': result.get('msg', '第三方系统拒绝了创建请求')
            }, status=400)

    except json.JSONDecodeError:
        return JsonResponse({'code': 400, 'msg': '前端传递的数据格式有误'}, status=400)

    except requests.exceptions.RequestException as e:
        # 专门捕获 requests 的网络异常 (如超时、第三方服务器宕机)
        return JsonResponse({'code': 502, 'msg': '对接第三方系统超时或失败，请稍后重试。'}, status=502)

    except Exception as e:
        # 兜底捕获其他所有异常 (例如 user.teacher_profile 不存在)
        return JsonResponse({'code': 500, 'msg': f'服务器内部异常: {str(e)}'}, status=500)

@require_GET
@teacher_required
def courseGet(request):
    user = request.user

    try:
        # 提取当前教师的 scode，用于只查询该老师自己名下的课程
        scode = user.teacher_profile.scode

        # 提取前端 AJAX 传来的分页和搜索参数 (附带默认值)
        page = request.GET.get('page', 1)
        size = request.GET.get('size', 10)
        search_keyword = request.GET.get('search', '').strip()

        # 安全类型转换
        try:
            page_int = int(page)
            size_int = int(size)
        except ValueError:
            page_int = 1
            size_int = 10

        # 组装请求第三方 API 的参数
        api = 'api/course/list'
        url = base_url + api

        # 构造发往第三方的数据字典
        payload = {
            'current': page_int,
            'size': size_int,
            'dutyUserId': scode,
            'courseName': search_keyword  # 将搜索词作为课程名进行模糊匹配
        }

        # 发送请求给第三方系统
        # 如果第三方是 GET 请求，用 params 传递：
        response = requests.get(url, params=payload, timeout=10)

        response.raise_for_status()

        # 解析第三方返回的 JSON
        result = response.json()

        # 判断第三方接口业务是否成功 (code: 0 代表成功)
        if result.get('code') == 200:
            return JsonResponse({
                'code': 0,
                'msg': '获取课程列表成功',
                'data': result.get('data')
            })
        else:
            return JsonResponse({
                'code': result.get('code', 400),
                'msg': result.get('msg', '第三方系统拒绝了查询请求')
            }, status=400)

    except requests.exceptions.RequestException as e:
        # 网络异常 (超时、对方服务器宕机)
        return JsonResponse({'code': 502, 'msg': '对接第三方系统超时或失败，请检查网络。'}, status=502)

    except Exception as e:
        # 兜底捕获
        return JsonResponse({'code': 500, 'msg': f'服务器内部异常: {str(e)}'}, status=500)


@require_POST
@teacher_required
def courseDelete(request):
    try:
        data = json.loads(request.body)

        course_id = data.get('courseId') or data.get('id')

        #基础参数校验
        if not course_id:
            return JsonResponse({'code': 400, 'msg': '缺少必须的课程ID参数'}, status=400)

        try:
            course_id_int = int(course_id)
        except ValueError:
            return JsonResponse({'code': 400, 'msg': '非法的课程ID格式'}, status=400)

        # 组装第三方 API 载荷
        # 注意：这里假设第三方的删除接口为 api/course/delete，请根据实际接口文档修改
        api = 'api/course/delete'
        url = base_url + api

        api_payload = {
            'courseId': course_id_int
        }
        print(course_id_int)

        # 发送请求给第三方系统进行删除
        response = requests.delete(url, data=api_payload, timeout=10)
        response.raise_for_status()

        # 解析第三方返回的 JSON
        result = response.json()
        print(result)

        # 判断第三方接口业务是否成功
        if result.get('code') == 200:
            return JsonResponse({
                'code': 200,
                'msg': '课程删除成功'
            })
        else:
            # 第三方系统报错（比如：该课程下还有学生，禁止删除）
            return JsonResponse({
                'code': result.get('code', 400),
                'msg': result.get('msg', '第三方系统拒绝了删除请求')
            }, status=400)

    except json.JSONDecodeError:
        return JsonResponse({'code': 400, 'msg': '前端传递的数据格式有误'}, status=400)

    except requests.exceptions.RequestException as e:
        # 网络异常 (超时、对方服务器宕机)
        return JsonResponse({'code': 502, 'msg': '对接第三方系统超时或失败，请稍后重试。'}, status=502)

    except Exception as e:
        # 兜底捕获
        return JsonResponse({'code': 500, 'msg': f'服务器内部异常: {str(e)}'}, status=500)


@require_POST
@teacher_required
def courseUpdate(request):
    user = request.user

    try:
        scode = user.teacher_profile.scode

        data = json.loads(request.body)
        course_id = data.get('id')
        course_name = data.get('courseName')
        status = data.get('status', 1)

        # 基础参数校验
        if not course_id:
            return JsonResponse({'code': 400, 'msg': '缺少必须的课程ID参数'}, status=400)

        if not course_name or str(course_name).strip() == '':
            return JsonResponse({'code': 400, 'msg': '课程名称不能为空'}, status=400)

        # 安全类型转换
        try:
            course_id_int = int(course_id)
            status_int = int(status)
        except ValueError:
            return JsonResponse({'code': 400, 'msg': '非法的参数格式'}, status=400)

        # 组装第三方 API 载荷 (与你提供的请求示例完全一致)
        # 这里假设第三方的修改接口为 api/course/update，请根据实际接口文档修改
        api = 'api/course/update'
        url = base_url + api

        api_payload = {
            'id': course_id_int,
            'courseName': course_name.strip(),
            'dutyUserId': scode,
            'status': status_int,
        }

        # 发送请求给第三方系统
        response = requests.post(url, json=api_payload, timeout=10)
        response.raise_for_status()

        # 解析第三方返回的 JSON
        result = response.json()

        # 判断第三方接口业务是否成功
        if result.get('code') == 200:
            return JsonResponse({
                'code': 0,
                'msg': '课程修改成功',
                'data': result.get('data')  # 原封不动把修改后的数据返回给前端
            })
        else:
            # 第三方系统返回了业务错误（例如：课程不存在、权限不足等）
            return JsonResponse({
                'code': result.get('code', 400),
                'msg': result.get('msg', '第三方系统拒绝了修改请求')
            }, status=400)

    except json.JSONDecodeError:
        return JsonResponse({'code': 400, 'msg': '前端传递的数据格式有误'}, status=400)

    except requests.exceptions.RequestException as e:
        # 网络异常 (超时、对方服务器宕机)
        return JsonResponse({'code': 502, 'msg': '对接第三方系统超时或失败，请稍后重试。'}, status=502)

    except Exception as e:
        # 兜底捕获
        return JsonResponse({'code': 500, 'msg': f'服务器内部异常: {str(e)}'}, status=500)

@teacher_required
def myClassList(request):
    return render(request,'lixiaoyue/myClassList.html')

@require_GET
@teacher_required
def myClassListGet(request):
    user = request.user

    try:
        # 提取当前教师的 scode
        scode = user.teacher_profile.scode

        # 提取前端 AJAX 传来的分页参数和搜索词
        page = request.GET.get('page', 1)
        size = request.GET.get('size', 10)
        search_keyword = request.GET.get('search', '').strip()

        # 安全类型转换
        try:
            page_int = int(page)
            size_int = int(size)
        except ValueError:
            page_int = 1
            size_int = 10

        # 组装请求第三方 API 的参数
        # 假设第三方班级查询接口为 api/schoolClass/page，请根据实际情况修改
        api = 'api/schoolClass/list'
        url = base_url + api

        # 核心参数是 dutyUserId (scode)，附加分页和搜索参数
        payload = {
            'userId': scode,
            #'current': page_int,
            #'size': size_int,
            #'schoolClassName': search_keyword
        }

        # 发起网络请求
        # 大部分查询列表的接口是 GET 请求，用 params 传递参数
        response = requests.get(url, params=payload, timeout=10)

        response.raise_for_status()

        # 解析并返回
        result = response.json()

        if result.get('code') == 200:
            # 数据结构完美契合，直接透传 data 给前端
            return JsonResponse({
                'code': 200,
                'msg': '获取班级列表成功',
                'data': result.get('data')
            })
        else:
            return JsonResponse({
                'code': result.get('code', 400),
                'msg': result.get('msg', '第三方系统拒绝了查询请求')
            }, status=400)

    except requests.exceptions.RequestException as e:
        # 捕获网络超时或连接拒绝等异常
        return JsonResponse({'code': 502, 'msg': '对接第三方系统超时或失败，请检查网络。'}, status=502)

    except Exception as e:
        # 兜底捕获其它所有内部报错
        return JsonResponse({'code': 500, 'msg': f'服务器内部异常: {str(e)}'}, status=500)


@require_GET
@teacher_required
def myClassListGetStudent(request):
    try:
        # 获取前端传来的参数
        class_id = request.GET.get('classId')
        page = request.GET.get('page', 1)
        size = request.GET.get('size', 10)
        search_keyword = request.GET.get('search', '').strip()

        # 基础校验
        if not class_id:
            return JsonResponse({'code': 400, 'msg': '缺少班级ID参数'}, status=400)

        # 安全类型转换
        try:
            class_id_int = int(class_id)
            page_int = int(page)
            size_int = int(size)
        except ValueError:
            return JsonResponse({'code': 400, 'msg': '参数格式错误'}, status=400)

        # 组装请求第三方 API 的参数
        # 假设第三方查询班级学生的接口为 api/schoolClass/students，请根据实际接口修改
        api = 'api/schoolClass/studentList'
        url = base_url + api

        # 这里的参数名 (如 classId) 需要和第三方接口文档对齐
        payload = {
            'schoolClassId': class_id_int,
            #'current': page_int,
            #'size': size_int,
            #'keyword': search_keyword  # 将前端的搜索词传给第三方，第三方根据姓名或学号模糊匹配
        }

        # 发起网络请求
        response = requests.get(url, params=payload, timeout=10)

        # 如果第三方严格要求用 POST 查询，请换成这行：
        # response = requests.post(url, json=payload, timeout=10)

        response.raise_for_status()

        # 解析并返回
        result = response.json()

        if result.get('code') == 200:
            # 数据结构完美契合，直接透传 data 给前端
            return JsonResponse({
                'code': 200,
                'msg': '获取学生名单成功',
                'data': result.get('data')
            })
        else:
            return JsonResponse({
                'code': result.get('code', 400),
                'msg': result.get('msg', '第三方系统拒绝了查询请求')
            }, status=400)

    except requests.exceptions.RequestException as e:
        # 捕获网络超时或连接拒绝等异常
        return JsonResponse({'code': 502, 'msg': '对接第三方系统超时或失败，请检查网络。'}, status=502)

    except Exception as e:
        # 兜底捕获其它所有内部报错
        return JsonResponse({'code': 500, 'msg': f'服务器内部异常: {str(e)}'}, status=500)

def myClassListGetId(request):
    try:
        course_name = request.GET.get('courseName', '')
        page = request.GET.get('pageNumber', 1)
        size = request.GET.get('pageSize', 100)  # 默认取100条以覆盖大部分课程
        sort_by = request.GET.get('sortBy', 'id')
        is_asc = request.GET.get('isAsc', 'true').lower() == 'true'

        api = 'api/course/list'
        url = base_url + api

        payload = {
            'courseName': course_name if course_name else None,
            'pageNumber': int(page),
            'pageSize': int(size),
            'sortBy': sort_by,
            'isAsc': is_asc
        }

        response = requests.get(url, params=payload, timeout=10)
        response.raise_for_status()

        result = response.json()
        print(result)

        if result.get('code') in [0, 200]:
            # 获取课程的分页记录
            data = result.get('data', {})
            records = data.get('records', [])

            return JsonResponse({
                'code': 0,
                'msg': '获取课程列表成功',
                'data': records  # 直接把数组给前端遍历
            })
        else:
            return JsonResponse({
                'code': result.get('code', 400),
                'msg': result.get('msg', '第三方系统获取课程失败')
            }, status=400)

    except requests.exceptions.RequestException as e:
        return JsonResponse({'code': 502, 'msg': '无法连接第三方课程系统'}, status=502)
    except Exception as e:
        return JsonResponse({'code': 500, 'msg': f'服务器内部错误: {str(e)}'}, status=500)

@require_POST
@teacher_required
def myClassListCreate(request):
    user = request.user

    try:
        # 提取当前登录教师在第三方系统中的唯一标识 (scode)
        scode = user.teacher_profile.scode
        dutyusername = user.teacher_profile.teacher_name
        gmtCreateTime = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # 解析前端传来的 JSON 数据
        data = json.loads(request.body)

        school_class_name = data.get('schoolClassName')
        course_id = data.get('courseId')
        stu_num = data.get('stuNum')
        status = data.get('status', 0)
        course_name = data.get('courseName')


        # 基础非空校验
        if not school_class_name or str(school_class_name).strip() == '':
            return JsonResponse({'code': 400, 'msg': '班级名称不能为空'}, status=400)

        if not course_id or not stu_num:
            return JsonResponse({'code': 400, 'msg': '所属课程ID和人数上限不能为空'}, status=400)

        # 安全类型转换：确保发给第三方的 ID 和数量是纯数字
        try:
            course_id_int = int(course_id)
            stu_num_int = int(stu_num)
            status_int = int(status)
        except ValueError:
            return JsonResponse({'code': 400, 'msg': '非法的参数格式，课程ID和人数必须为数字'}, status=400)

        # 组装发往第三方的 API 载荷
        api = 'api/schoolClass/create'
        url = base_url + api

        api_payload = {
            'schoolClassName': school_class_name.strip(),
            'courseId': course_id_int,
            'courseName': course_name,
            'stuNum': stu_num_int,
            'status': status_int,
            'dutyUserId': scode,
            'dutyUserName': dutyusername,
            'gmtCreateTime': gmtCreateTime,
        }

        # 发送网络请求进行创建
        response = requests.post(url, json=api_payload, timeout=10)

        # 捕获 HTTP 级别的错误（如 404, 500 等）
        response.raise_for_status()

        # 解析第三方返回的 JSON
        result = response.json()

        # 判断第三方接口业务是否成功
        if result.get('code') == 200:
            return JsonResponse({
                'code': 200,
                'msg': '班级创建成功',
                'data': result.get('data')
            })
        else:
            # 捕获业务报错（如：课程ID不存在，或者班级重名）
            return JsonResponse({
                'code': result.get('code', 400),
                'msg': result.get('msg', '第三方系统拒绝了创建请求')
            }, status=400)

    except json.JSONDecodeError:
        return JsonResponse({'code': 400, 'msg': '前端传递的数据格式有误'}, status=400)

    except requests.exceptions.RequestException as e:
        # 捕获请求第三方接口时的网络超时或连接失败
        return JsonResponse({'code': 502, 'msg': '对接第三方系统超时或失败，请检查网络。'}, status=502)

    except Exception as e:
        # 兜底捕获其它不可预见的异常
        return JsonResponse({'code': 500, 'msg': f'服务器内部异常: {str(e)}'}, status=500)


@teacher_required
def courseList(request):
    return render(request,'lixiaoyue/courseList.html')

def applicationList(request):
    return render(request,'lixiaoyue/applicationList.html')

@require_GET
@teacher_required
def applicationGet(request):
    user = request.user

    try:
        # 提取当前登录教师在第三方系统中的唯一标识 (scode)
        # 这一步非常关键，作为 dutyUserId 保证老师只能看到自己班级的申请
        scode = user.teacher_profile.scode

        # 提取前端 AJAX 传来的分页参数和搜索词
        page = request.GET.get('page', 1)
        size = request.GET.get('size', 10)
        search_keyword = request.GET.get('search', '').strip()

        # 安全类型转换
        try:
            page_int = int(page)
            size_int = int(size)
        except ValueError:
            page_int = 1
            size_int = 10

        # 组装请求第三方 API 的参数
        # 假设第三方查询申请列表的接口为 api/application/page，请根据实际接口文档修改
        api = 'api/application/list'
        url = base_url + api

        # 构造发往第三方的载荷
        payload = {
            'dutyUserId': scode,  # 核心查询条件：该老师名下的申请
            'current': page_int,  # 当前页码
            'size': size_int,  # 每页条数
        }

        # 如果有搜索词，动态加入 (假设第三方接收的参数名为 keyword)
        if search_keyword:
            payload['keyword'] = search_keyword

        # 发起网络请求
        # 分页查询通常是 GET 请求，用 params 传递参数
        response = requests.get(url, params=payload, timeout=10)

        # 如果第三方严格要求用 POST 查询，请换成这行：
        # response = requests.post(url, json=payload, timeout=10)

        response.raise_for_status()

        # 解析并返回
        result = response.json()

        # 判断第三方接口业务是否成功 (假设 code: 0 代表成功)
        if result.get('code') == 200:
            return JsonResponse({
                'code': 200,
                'msg': '获取申请列表成功',
                'data': result.get('data')
            })
        else:
            return JsonResponse({
                'code': result.get('code', 400),
                'msg': result.get('msg', '第三方系统拒绝了查询请求')
            }, status=400)

    except requests.exceptions.RequestException as e:
        # 捕获网络超时或连接拒绝等异常
        return JsonResponse({'code': 502, 'msg': '对接第三方系统超时或失败，请检查网络。'}, status=502)

    except Exception as e:
        # 兜底捕获其它所有内部报错
        return JsonResponse({'code': 500, 'msg': f'服务器内部异常: {str(e)}'}, status=500)


def applicationHandle(request):
    try:
        # 解析前端传来的 JSON 数据
        data = json.loads(request.body)

        apply_id = data.get('id')
        status = data.get('status')
        remark = data.get('remark', '')

        # 基础参数校验
        if not apply_id or status is None:
            return JsonResponse({'code': 400, 'msg': '缺少申请ID或处理状态参数'}, status=400)

        # 安全类型转换：把字符串形式的雪花 ID 转回 Python 超大整数
        try:
            apply_id_int = int(apply_id)
            status_int = int(status)
        except ValueError:
            return JsonResponse({'code': 400, 'msg': '非法的参数格式'}, status=400)

        if status_int == 0:
            is_pass = True
        elif status_int == 1:
            is_pass = False
        else:
            return JsonResponse({'code': 400, 'msg': '未知的处理状态指令'}, status=400)

        # 组装发往第三方 API 的载荷
        # 假设第三方处理申请的接口为 api/application/handle，请根据实际接口修改
        api = 'api/application/handle'
        url = base_url + api

        api_payload = {
            'id': apply_id_int,  # 19位雪花ID (int64)
            'isPass': is_pass,  # 布尔值 boolean
            'remark': str(remark).strip()  # 备注说明 string
        }

        # 发送请求给第三方系统进行处理
        response = requests.post(url, json=api_payload, timeout=10)
        print(response.json())

        # 拦截 404/500 等 HTTP 级网络错误
        response.raise_for_status()

        # 解析第三方返回的 JSON
        result = response.json()

        # 判断第三方接口业务是否成功 (code: 0 代表成功)
        if result.get('code') == 0:
            return JsonResponse({
                'code': 0,
                'msg': '申请处理成功'
            })
        else:
            # 捕获第三方业务报错
            return JsonResponse({
                'code': result.get('code', 400),
                'msg': result.get('msg', '第三方系统拒绝了处理请求')
            }, status=400)

    except json.JSONDecodeError:
        return JsonResponse({'code': 400, 'msg': '前端传递的数据格式有误'}, status=400)

    except requests.exceptions.RequestException as e:
        # 捕获网络超时或连接拒绝等异常
        return JsonResponse({'code': 502, 'msg': '对接第三方系统超时或失败，请检查网络。'}, status=502)

    except Exception as e:
        # 兜底捕获其它不可预见的内部异常
        return JsonResponse({'code': 500, 'msg': f'服务器内部异常: {str(e)}'}, status=500)


def homeworkList(request):
    return render(request,'lixiaoyue/homeworkList.html')


@teacher_required
def homeworkCreate(request):
    user = request.user

    try:
        scode = user.teacher_profile.scode
        creatorName = user.teacher_profile.teacher_name

        # 解析前端传来的 JSON 数据
        data = json.loads(request.body)

        title = data.get('title')
        course_id = data.get('courseId')
        school_class_id = data.get('schoolClassId')
        grades_format = data.get('grades')
        content = data.get('content')
        course_name = data.get('courseName')

        # 基础非空校验
        if not title or not content:
            return JsonResponse({'code': 400, 'msg': '作业题目和内容不能为空'}, status=400)

        if not course_id or not school_class_id:
            return JsonResponse({'code': 400, 'msg': '必须指定所属课程和发布班级'}, status=400)

        # 安全类型转换：确保 ID 是数字，防止意外的数据类型导致第三方系统报错
        try:
            course_id_int = int(course_id)
            class_id_int = int(school_class_id)
        except ValueError:
            return JsonResponse({'code': 400, 'msg': '课程ID和班级ID必须为数字'}, status=400)

        api = 'api/homework/publish'
        url = base_url + api

        api_payload = {
            'title': title.strip(),
            'courseId': course_id_int,
            'courseName': course_name,
            'schoolClassId': class_id_int,
            'grades': grades_format.strip() if grades_format else '',
            'content': content,
            'creatorId': scode,
            'creatorName': creatorName,
        }

        # 发起网络请求
        response = requests.post(url, json=api_payload, timeout=10)

        # 捕获 HTTP 级别的错误（如 404, 500 等）
        response.raise_for_status()

        # 解析第三方返回的 JSON
        result = response.json()

        # 判断第三方接口业务是否成功
        if result.get('code') == 200:
            return JsonResponse({
                'code': 200,
                'msg': '作业发布成功',
                'data': result.get('data')
            })
        else:
            # 捕获第三方业务报错（例如：班级不存在、课程不属于该老师等）
            return JsonResponse({
                'code': result.get('code', 400),
                'msg': result.get('msg', '第三方系统拒绝了发布请求')
            }, status=400)

    except json.JSONDecodeError:
        return JsonResponse({'code': 400, 'msg': '前端传递的数据格式有误'}, status=400)

    except requests.exceptions.RequestException as e:
        # 捕获请求第三方接口时的网络超时或连接失败
        return JsonResponse({'code': 502, 'msg': '对接第三方系统超时或失败，请检查网络。'}, status=502)

    except Exception as e:
        # 兜底捕获其它不可预见的异常
        return JsonResponse({'code': 500, 'msg': f'服务器内部异常: {str(e)}'}, status=500)

def homeworkDelete(request):
    try:
        # 解析前端传来的 JSON 数据
        data = json.loads(request.body)

        # 兼容处理：获取 id 或者 homeworkId
        homework_id = data.get('id') or data.get('homeworkId')

        # 基础参数校验
        if not homework_id:
            return JsonResponse({'code': 400, 'msg': '缺少必须的作业ID参数'}, status=400)

        try:
            homework_id_int = int(homework_id)
        except ValueError:
            return JsonResponse({'code': 400, 'msg': '非法的作业ID格式'}, status=400)

        #
        # 注意：这里假设第三方的删除作业接口为 api/homework/delete，请根据实际接口文档修改
        api = f'/api/homework/delete/{homework_id_int}'
        url = base_url + api

        # 发送请求给第三方系统进行删除
        response = requests.post(url, timeout=10)

        # 拦截 404/500 等 HTTP 网络级错误
        response.raise_for_status()

        # 解析第三方返回的 JSON
        result = response.json()

        # 判断第三方接口业务是否成功 (code: 0 代表成功)
        if result.get('code') == 200:
            return JsonResponse({
                'code': 200,
                'msg': '作业删除成功'
            })
        else:
            # 捕获第三方业务报错（例如：该作业已有学生提交，禁止删除）
            return JsonResponse({
                'code': result.get('code', 400),
                'msg': result.get('msg', '第三方系统拒绝了删除请求')
            }, status=400)

    except json.JSONDecodeError:
        return JsonResponse({'code': 400, 'msg': '前端传递的数据格式有误'}, status=400)

    except requests.exceptions.RequestException as e:
        # 捕获请求第三方接口时的网络超时或连接失败
        return JsonResponse({'code': 502, 'msg': '对接第三方系统超时或失败，请检查网络。'}, status=502)

    except Exception as e:
        # 兜底捕获其它不可预见的异常
        return JsonResponse({'code': 500, 'msg': f'服务器内部异常: {str(e)}'}, status=500)

def homeworkCheak(request):
    try:
        # 解析前端传来的 JSON 数据
        data = json.loads(request.body)

        # 获取前端传来的核心参数
        homework_id = data.get('homeworkId')
        grades = data.get('grades')
        remark = data.get('remark', '')
        # 获取学生/提交人的 ID
        owner_id = data.get('ownerId')

        # 基础参数校验
        if not homework_id or not grades:
            return JsonResponse({'code': 400, 'msg': '缺少作业ID或成绩参数'}, status=400)

        # 安全类型转换：把超大字符串 ID 转回 Python 整数
        try:
            homework_id_int = int(homework_id)
            owner_id_int = int(owner_id) if owner_id else None
        except ValueError:
            return JsonResponse({'code': 400, 'msg': '非法的ID格式'}, status=400)

        # 组装发往第三方 API 的载荷
        # 注意：这里假设第三方的批改接口为 api/homework/check，请根据实际接口修改
        api = 'api/homework/finishCheck'
        url = base_url + api

        # 严格按照你提供的参数结构组装
        api_payload = {
            'homeworkId': homework_id_int,
            'grades': str(grades).strip(),  # 成绩可能是 "95" 也可能是 "A"
            'remark': str(remark).strip()
        }

        # 【兼容保护】：如果第三方接口确实需要指定学生，我们安全地将其加入
        if owner_id_int:
            api_payload['userId'] = owner_id_int  # 视第三方接口文档，可能叫 userId
            api_payload['ownerId'] = owner_id_int  # 也可能叫 ownerId

        # 发送请求给第三方系统进行批改
        response = requests.post(url, json=api_payload, timeout=10)

        # 拦截 404/500 等 HTTP 级网络错误
        response.raise_for_status()

        # 解析第三方返回的 JSON
        result = response.json()

        # 判断第三方接口业务是否成功 (code: 0 代表成功)
        if result.get('code') == 200:
            return JsonResponse({
                'code': 200,
                'msg': '批改成功'
            })
        else:
            # 捕获第三方业务报错（例如：成绩格式不符合要求）
            return JsonResponse({
                'code': result.get('code', 400),
                'msg': result.get('msg', '第三方系统拒绝了批改请求')
            }, status=400)

    except json.JSONDecodeError:
        return JsonResponse({'code': 400, 'msg': '前端传递的数据格式有误'}, status=400)

    except requests.exceptions.RequestException as e:
        # 捕获网络超时或连接拒绝等异常
        return JsonResponse({'code': 502, 'msg': '对接第三方系统超时或失败，请检查网络。'}, status=502)

    except Exception as e:
        # 兜底捕获其它不可预见的内部异常
        return JsonResponse({'code': 500, 'msg': f'服务器内部异常: {str(e)}'}, status=500)

def homeworkGet(request):
    user = request.user

    try:
        # 提取当前教师在第三方系统中的唯一标识 (scode)
        scode = user.teacher_profile.scode

        # 提取前端 AJAX 传来的分页参数和搜索词
        page = request.GET.get('page', 1)
        size = request.GET.get('size', 10)
        search_keyword = request.GET.get('search', '').strip()

        # 安全类型转换
        try:
            page_int = int(page)
            size_int = int(size)
        except ValueError:
            page_int = 1
            size_int = 10

        # 组装请求第三方 API 的参数
        # 假设第三方分页查询作业的接口为 api/homework/page，请根据实际接口修改
        api = 'api/homework/list'
        url = base_url + api

        # 构造发往第三方的载荷
        payload = {
            'userId': scode,  # 关键：只查询该老师 (scode) 创建的作业
            'pageNumber': page_int,  # 当前页码
            'pageSize': size_int,  # 每页条数
            #'title': search_keyword  # 搜索词（通常按作业 title 模糊匹配）
        }

        # 发起网络请求
        # 分页查询通常是 GET 请求
        response = requests.get(url, params=payload, timeout=10)

        # 如果第三方接口是 POST 请求，请将上面那行注释掉，使用下面这行：
        # response = requests.post(url, json=payload, timeout=10)

        response.raise_for_status()

        # 解析并返回
        result = response.json()

        # 判断第三方接口业务是否成功
        if result.get('code') == 200:
            # 数据结构完美契合，直接透传 data 给前端
            # 前端需要的 records, total, current 都在这个 data 里
            return JsonResponse({
                'code': 200,
                'msg': '获取作业列表成功',
                'data': result.get('data')
            })
        else:
            return JsonResponse({
                'code': result.get('code', 400),
                'msg': result.get('msg', '第三方系统拒绝了查询请求')
            }, status=400)

    except requests.exceptions.RequestException as e:
        # 捕获网络超时或连接拒绝等异常
        return JsonResponse({'code': 502, 'msg': '对接第三方系统超时或失败，请检查网络。'}, status=502)

    except Exception as e:
        # 兜底捕获其它所有内部报错
        return JsonResponse({'code': 500, 'msg': f'服务器内部异常: {str(e)}'}, status=500)

@require_GET
@teacher_required
def homeworkListStudentGet(request):
    try:
        # 提取前端传来的核心参数和筛选参数
        homework_id = request.GET.get('homeworkId')
        page = request.GET.get('page', 1)
        size = request.GET.get('size', 10)
        search_keyword = request.GET.get('search', '').strip()
        status_filter = request.GET.get('status', '')

        # 基础参数校验
        if not homework_id:
            return JsonResponse({'code': 400, 'msg': '缺少作业ID参数'}, status=400)

        # 安全类型转换
        try:
            homework_id_int = int(homework_id)  # Python 原生支持超大整数，完美接住前端的字符串雪花 ID
            page_int = int(page)
            size_int = int(size)
        except ValueError:
            return JsonResponse({'code': 400, 'msg': '非法的参数格式'}, status=400)


        api = 'api/homework/studentByHomework/page'
        url = base_url + api

        payload = {
            'homeworkId': homework_id_int,
            'pageNumber': page_int,
            'pageSize': size_int,
        }

        # 选填的筛选参数
        if search_keyword:
            payload['userName'] = search_keyword  # 按学生姓名搜索

        if status_filter != '':
            try:
                payload['status'] = int(status_filter)  # 0=待批改, 1=已批改
            except ValueError:
                pass

        # 发起网络请求
        # 查询列表接口一般为 GET 请求
        response = requests.get(url, params=payload, timeout=10)

        # 如果第三方是 POST 接口查询，请换成这行：
        # response = requests.post(url, json=payload, timeout=10)

        response.raise_for_status()

        # 解析并返回
        result = response.json()

        if result.get('code') == 200:
            # 这里的 result.get('data') 完美包含 current, pages, records (含 userName, file, grades等), size, total
            return JsonResponse({
                'code': 200,
                'msg': '获取学生提交记录成功',
                'data': result.get('data')
            })
        else:
            return JsonResponse({
                'code': result.get('code', 400),
                'msg': result.get('msg', '第三方系统拒绝了查询请求')
            }, status=400)

    except requests.exceptions.RequestException as e:
        return JsonResponse({'code': 502, 'msg': '对接第三方系统超时或失败，请检查网络。'}, status=502)

    except Exception as e:
        return JsonResponse({'code': 500, 'msg': f'服务器内部异常: {str(e)}'}, status=500)


def homeworkStudentByHomeworkPage(request):
    return render(request,'lixiaoyue/homeworkSubmission.html')

def classSquareList(request):
    return render(request,'lixiaoyue/classSquare.html')

@require_GET
@student_required
def classSquareGet(request):

    if request.method == 'GET':

        payload = {
            'pageNumber': request.GET.get('pageNumber', 1),
            'pageSize': request.GET.get('pageSize', 10),
            'schoolClassName': request.GET.get('schoolClassName', '').strip(),
            'userId': request.GET.get('userId', ''),
            'isAsc': request.GET.get('isAsc', 'false'),
            'sortBy': request.GET.get('sortBy', 'gmtCreateTime'),
            'courseId': request.GET.get('courseId', ''),
            'courseName': request.GET.get('courseName', '')
        }

        # 清理掉值为空的参数，避免给第三方后端造成解析困扰
        payload = {k: v for k, v in payload.items() if v}

        # 定义第三方真实的 API 地址 (替换为实际的后端URL)
        api = 'api/schoolClass/list'
        url = base_url + api

        try:
            # 发送 GET 请求到第三方后端
            response = requests.get(url, params= payload, timeout=5)

            if response.status_code == 200:

                res_data = response.json()
                return JsonResponse(res_data)
            else:
                #第三方接口报错（非 200）
                return JsonResponse({
                    "code": response.status_code,
                    "msg": f"第三方接口请求异常: HTTP {response.status_code}",
                    "data": None
                })

        except requests.exceptions.Timeout:
            return JsonResponse({
                "code": -1,
                "msg": "请求第三方接口超时，请稍后再试",
                "data": None
            })
        except requests.exceptions.RequestException as e:
            return JsonResponse({
                "code": -1,
                "msg": f"请求第三方接口失败: {str(e)}",
                "data": None
            })

    return JsonResponse({"code": 405, "msg": "Method Not Allowed"})

@require_POST
@student_required
def classSquareApply(request):
    user = request.user

    try:
        # 提取当前登录学生在第三方系统中的唯一标识 (scode)
        # 这一步非常关键，作为 userId 保证了“谁登录，就是谁在申请”
        user_id = user.student_profile.scode

        # 解析前端传来的 JSON 数据
        data = json.loads(request.body)

        school_class_id = data.get('schoolClassId')

        # 基础参数校验
        if not school_class_id:
            return JsonResponse({'code': 400, 'msg': '缺少目标班级ID参数'}, status=400)

        try:
            school_class_id_int = int(school_class_id)
        except ValueError:
            return JsonResponse({'code': 400, 'msg': '非法的班级ID格式'}, status=400)

        api = '/api/schoolClass/apply'
        url = base_url + api

        # 严格按照你要求的结构组装 JSON
        api_payload = {
            'schoolClassId': school_class_id_int,
            'userId': user_id  #
        }

        # 发送请求给第三方系统进行处理
        response = requests.post(url, json=api_payload, timeout=10)

        # 拦截 404/500 等 HTTP 级网络错误
        response.raise_for_status()

        # 解析第三方返回的 JSON
        result = response.json()

        # 判断第三方接口业务是否成功 (code: 0 代表成功)
        if result.get('code') == 0:
            return JsonResponse({
                'code': 0,
                'msg': '申请已发送，请等待教师审核'
            })
        else:
            # 捕获第三方业务报错（例如：已经申请过了、班级人数已满等）
            return JsonResponse({
                'code': result.get('code', 400),
                'msg': result.get('msg', '申请失败，第三方系统拒绝了请求')
            }, status=400)

    except json.JSONDecodeError:
        return JsonResponse({'code': 400, 'msg': '前端传递的数据格式有误'}, status=400)

    except requests.exceptions.RequestException as e:
        # 捕获网络超时或连接拒绝等异常
        return JsonResponse({'code': 502, 'msg': '对接第三方系统超时或失败，请检查网络。'}, status=502)

    except Exception as e:
        # 兜底捕获其它不可预见的内部异常
        return JsonResponse({'code': 500, 'msg': f'服务器内部异常: {str(e)}'}, status=500)


def myApplicationList(request):
    return render(request,'lixiaoyue/myApplication.html')

@require_GET
@student_required
def myApplicationListGet(request):
    user = request.user

    try:
        scode = user.student_profile.scode

        page = request.GET.get('page', 1)
        size = request.GET.get('size', 10)
        search_keyword = request.GET.get('search', '').strip()
        status_filter = request.GET.get('status', '')

        try:
            page_int = int(page)
            size_int = int(size)
        except ValueError:
            page_int = 1
            size_int = 10

        api = 'api/application/list'
        url = base_url + api

        # 构造发往第三方的载荷
        payload = {
            'applicatorId': scode,  # 关键查询字段：只查该学生的申请 (有时第三方可能命名为 applicatorId)
            'pageNumber': page_int,  # 当前页码
            'pageSize': size_int,  # 每页条数
        }

        # 动态附加筛选条件
        if search_keyword:
            payload['schoolClassName'] = search_keyword  # 按班级或课程搜索，具体视第三方支持的字段而定

        if status_filter != '':
            try:
                payload['status'] = int(status_filter)  # 0=审核中, 1=已通过, 2=已拒绝
            except ValueError:
                pass

        response = requests.get(url, params=payload, timeout=10)

        # 如果第三方严格要求用 POST 查询，请换成这行：
        # response = requests.post(url, json=payload, timeout=10)

        response.raise_for_status()

        # 解析并返回
        result = response.json()

        # 判断第三方接口业务是否成功 (假设 code: 0 代表成功)
        if result.get('code') == 200:
            # 数据结构完美契合，直接透传 data 给前端
            # 前端需要的 records, total, current, pages 都在这里面
            return JsonResponse({
                'code': 200,
                'msg': '获取我的申请记录成功',
                'data': result.get('data')
            })
        else:
            return JsonResponse({
                'code': result.get('code', 400),
                'msg': result.get('msg', '第三方系统拒绝了查询请求')
            }, status=400)

    except requests.exceptions.RequestException as e:
        # 捕获网络超时或连接拒绝等异常
        return JsonResponse({'code': 502, 'msg': '对接第三方系统超时或失败，请检查网络。'}, status=502)

    except Exception as e:
        # 兜底捕获其它所有内部报错
        return JsonResponse({'code': 500, 'msg': f'服务器内部异常: {str(e)}'}, status=500)

def classStudentList(request):
    return render(request,'lixiaoyue/classStudentList.html')

def myClass(request):
    return render(request,'lixiaoyue/myClass.html')

def myClassGet(request):
    user = request.user

    try:
        user_id = user.student_profile.scode

        page = request.GET.get('page', 1)
        size = request.GET.get('size', 10)
        search_name = request.GET.get('search', '').strip()

        # 可选的其他过滤参数
        course_id = request.GET.get('courseId')
        course_name = request.GET.get('courseName')
        sort_by = request.GET.get('sortBy', 'gmtCreateTime')
        is_asc = request.GET.get('isAsc', 'false').lower() == 'true'

        api = 'api/schoolClass/myClassList'
        url = base_url + api

        # 严格对齐你提供的参数文档
        payload = {
            'id': user_id,  # 必传：当前学生身份
            'pageNumber': int(page),
            'pageSize': int(size),
            'schoolClassName': search_name if search_name else None,
            'courseId': int(course_id) if course_id else None,
            'courseName': course_name if course_name else None,
            'sortBy': sort_by,  # string
            'isAsc': is_asc  # boolean
        }


        response = requests.get(url, params=payload, timeout=10)
        response.raise_for_status()

        result = response.json()

        if result.get('code') in [0, 200]:
            # 数据结构透传给前端，前端会自动处理 pages 为 null 的情况（我们之前写了计算逻辑）
            return JsonResponse({
                'code': 0,
                'msg': '获取班级列表成功',
                'data': result.get('data')
            })
        else:
            return JsonResponse({
                'code': result.get('code', 400),
                'msg': result.get('msg', '第三方系统拒绝了查询请求')
            }, status=400)

    except requests.exceptions.RequestException as e:
        return JsonResponse({'code': 502, 'msg': '对接第三方系统超时或失败'}, status=502)

    except Exception as e:
        return JsonResponse({'code': 500, 'msg': f'服务器内部异常: {str(e)}'}, status=500)

@require_GET
@student_required
def myClassStudentGet(request):
    try:
        class_id = request.GET.get('classId')
        page = request.GET.get('page', 1)
        size = request.GET.get('size', 10)
        search_keyword = request.GET.get('search', '').strip()

        # 基础参数校验
        if not class_id:
            return JsonResponse({'code': 400, 'msg': '缺少班级ID参数'}, status=400)

        # 安全类型转换：把字符串形式的雪花 ID 转回 Python 超大整数
        try:
            class_id_int = int(class_id)
            page_int = int(page)
            size_int = int(size)
        except ValueError:
            return JsonResponse({'code': 400, 'msg': '非法的参数格式'}, status=400)

        # 组装发往第三方 API 的载荷
        # 假设第三方查询班级成员的接口为 api/schoolClass/student/page，请根据实际接口修改
        api = 'api/schoolClass/studentList'
        url = base_url + api

        # 严格按照要求，将参数命名为 schoolClassId
        payload = {
            'schoolClassId': class_id_int,  # 核心查询条件
            'pageNumber': page_int,  # 当前页码
            'pageSize': size_int,  # 每页条数
        }

        # 动态附加搜索条件（假设第三方接收的参数名为 keyword 或者 searchName）
        if search_keyword:
            payload['keyword'] = search_keyword

        # 列表查询一般为 GET 请求，使用 params 传递查询字符串
        response = requests.get(url, params=payload, timeout=10)

        # 如果第三方系统要求 POST 请求，请换成下面这行：
        # response = requests.post(url, json=payload, timeout=10)

        # 拦截 404/500 等 HTTP 级网络错误
        response.raise_for_status()

        # 解析第三方返回的 JSON
        result = response.json()

        # 判断第三方接口业务是否成功 (假设 code: 0 代表成功)
        if result.get('code') == 200:
            return JsonResponse({
                'code': 200,
                'msg': '获取班级成员成功',
                'data': result.get('data')
            })
        else:
            # 捕获第三方业务报错
            return JsonResponse({
                'code': result.get('code', 400),
                'msg': result.get('msg', '第三方系统拒绝了查询请求')
            }, status=400)

    except requests.exceptions.RequestException as e:
        # 捕获网络超时或连接拒绝等异常
        return JsonResponse({'code': 502, 'msg': '对接第三方系统超时或失败，请检查网络。'}, status=502)

    except Exception as e:
        # 兜底捕获其它不可预见的内部异常
        return JsonResponse({'code': 500, 'msg': f'服务器内部异常: {str(e)}'}, status=500)

def myHomework(request):
    return render(request,'lixiaoyue/myHomework.html')
@require_GET
@student_required
def myHomeworkGet(request):
    user = request.user

    try:
        scode = user.student_profile.scode

        page = request.GET.get('page', 1)
        size = request.GET.get('size', 10)
        search_keyword = request.GET.get('search', '').strip()
        status_filter = request.GET.get('status', '')

        # 安全类型转换
        try:
            page_int = int(page)
            size_int = int(size)
        except ValueError:
            page_int = 1
            size_int = 10

        api = 'api/homework/myHomeworkList'
        url = base_url + api

        payload = {
            'studentUserId': scode,  # 关键查询字段：只查该学生(scode)的作业
            'pageNumber': page_int,  # 当前页码
            'pageSize': size_int,  # 每页条数
        }

        # 动态附加筛选条件
        if search_keyword:
            payload['homeworkTitle'] = search_keyword  # 按作业标题搜索（或第三方规定的 keyword 字段）

        if status_filter != '':
            try:
                payload['status'] = int(status_filter)  # 0=待提交, 1=待批改, 2=已批改
            except ValueError:
                pass


        response = requests.get(url, params=payload, timeout=10)

        # 如果第三方严格要求用 POST 查询，请换成下面这行：
        # response = requests.post(url, json=payload, timeout=10)

        response.raise_for_status()

        result = response.json()

        if result.get('code') == 200:
            # 数据结构完美契合，直接透传 data 给前端
            # 前端需要的 records, total, current, pages 都在这里面
            return JsonResponse({
                'code': 200,
                'msg': '获取作业列表成功',
                'data': result.get('data')
            })
        else:
            return JsonResponse({
                'code': result.get('code', 400),
                'msg': result.get('msg', '第三方系统拒绝了查询请求')
            }, status=400)

    except requests.exceptions.RequestException as e:
        # 捕获网络超时或连接拒绝等异常
        return JsonResponse({'code': 502, 'msg': '对接第三方系统超时或失败，请检查网络。'}, status=502)

    except Exception as e:
        # 兜底捕获其它所有内部报错
        return JsonResponse({'code': 500, 'msg': f'服务器内部异常: {str(e)}'}, status=500)



import re
@require_POST
@student_required
def myHomeworkSubmit(request):
    user = request.user

    try:
        # 1. 提取当前登录学生 ID
        owner_id = user.student_profile.scode

        # 2. 提取表单数据
        homework_id = request.POST.get('homeworkId')
        submission_id = request.POST.get('id')
        content = request.POST.get('content', '解答详见附件')

        user_agent = request.META.get('HTTP_USER_AGENT', 'Unknown Device')
        device_info = user_agent[:255]

        if not homework_id:
            return JsonResponse({'code': 400, 'msg': '缺少作业ID参数'}, status=400)

        try:
            homework_id_int = int(homework_id)
            submission_id_int = int(submission_id) if submission_id else None
        except ValueError:
            return JsonResponse({'code': 400, 'msg': '非法的ID格式'}, status=400)

        # 3. 把附件传给自己系统的文件服务器获取静态 URL
        file_obj = request.FILES.get('file')
        file_url = ""
        file_size_str = ""

        if file_obj:
            if file_obj.size > 10 * 1024 * 1024:
                return JsonResponse({'code': 400, 'msg': '文件大小不能超过 10MB'}, status=400)

            size_mb = file_obj.size / (1024 * 1024)
            file_size_str = f"{size_mb:.2f} MB"

            file_obj.seek(0)  # 保证指针在开头

            upload_api = 'api/file/upload/single'
            upload_url = base_url + upload_api
            files_to_sys = {
                'file': (file_obj.name, file_obj.read(), file_obj.content_type)
            }

            try:
                sys_upload_resp = requests.post(upload_url, files=files_to_sys, timeout=30)
                sys_upload_resp.raise_for_status()
                upload_result = sys_upload_resp.json()

                if upload_result.get('code') in [0, 200]:
                    file_url = upload_result.get('data', {}).get('path', '')
                else:
                    return JsonResponse({'code': 400, 'msg': f"系统文件上传失败: {upload_result.get('msg')}"},
                                        status=400)
            except requests.exceptions.RequestException:
                return JsonResponse({'code': 502, 'msg': '系统文件服务连接失败'}, status=502)

            if file_obj:
                file_obj.seek(0)

        # 4. 同步调用大模型打分
        # ========================================================
        ai_grades = ""
        ai_remark = "AI打分服务暂时不可用，请等待教师手动批阅。"
        ai_status = 0  # 默认 0: 未批改

        if file_obj:
            # 读取文件名和字节流，传给我们的 utils
            file_name = file_obj.name
            file_bytes = file_obj.read()

            # 调用整合好的 AI 评分函数
            ai_result = get_evaluation_result(file_name, file_bytes)
            print(ai_result)

            if ai_result.get("success"):
                ai_grades = str(ai_result.get("score", ""))
                ai_remark = str(ai_result.get("comment", ""))
                ai_status = 1  # 1: AI已批改 (待教师确认)
            else:
                ai_remark = ai_result.get("error")
                print(f"AI打分失败警告: {ai_remark}")
        else:
            ai_remark = "未上传附件，无法进行AI评分"

        # 5. 组装最终 Payload 存入底层系统
        submit_api = 'api/homework/doHomework'
        submit_url = base_url + submit_api

        payload = {
            "homeworkId": homework_id_int,
            "ownerId": owner_id,
            "content": content,
            "device": device_info,
            "file": file_url,
            "size": file_size_str,
            "status": ai_status,  # 使用动态获取的状态
            "grades": ai_grades,  # 直接填入提取出的分数
            "remark": ai_remark,  # 直接填入提取出的评语
            "homeworkTitle": ""
        }

        if submission_id_int:
            payload["id"] = submission_id_int

        # 发送数据
        response = requests.post(submit_url, json=payload, timeout=10)
        response.raise_for_status()

        result = response.json()

        if result.get('code') in [0, 200]:
            return JsonResponse({
                'code': 200,
                'msg': '作业提交成功并已完成AI初审',
                'data': result.get('data')
            })
        else:
            return JsonResponse({
                'code': result.get('code', 400),
                'msg': result.get('msg', '提交失败')
            }, status=400)

    except requests.exceptions.RequestException as e:
        return JsonResponse({'code': 502, 'msg': '对接业务系统超时或失败，请检查网络。'}, status=502)
    except Exception as e:
        return JsonResponse({'code': 500, 'msg': f'服务器内部异常: {str(e)}'}, status=500)

@require_GET
@student_required  # 启用学生权限校验
def myHomeworkDetail(request):
    user = request.user

    try:
        user_id = user.student_profile.scode

        homework_id = request.GET.get('homeworkId')

        # 基础参数校验
        if not homework_id:
            return JsonResponse({'code': 400, 'msg': '缺少作业ID参数'}, status=400)

        try:
            homework_id_int = int(homework_id)
        except ValueError:
            return JsonResponse({'code': 400, 'msg': '非法的作业ID格式'}, status=400)

        api = 'api/homework/detail'
        url = base_url + api

        payload = {
            'homeworkId': homework_id_int,
            'userId': user_id
        }

        response = requests.get(url, params=payload, timeout=10)

        # 如果第三方系统严格要求用 POST 查询详情，请换成下面这行：
        # response = requests.post(url, json=payload, timeout=10)

        response.raise_for_status()

        result = response.json()

        # 判断第三方接口业务是否成功 (假设 code: 0 代表成功)
        if result.get('code') == 200:
            # 响应结构完美契合，直接透传 data 对象给前端
            # 前端需要的 content, file, grades, status 等都会被自动渲染
            return JsonResponse({
                'code': 200,
                'msg': '获取作业详情成功',
                'data': result.get('data')
            })
        else:
            return JsonResponse({
                'code': result.get('code', 400),
                'msg': result.get('msg', '第三方系统拒绝了查询请求')
            }, status=400)

    except requests.exceptions.RequestException as e:
        # 捕获网络超时或连接拒绝等异常
        return JsonResponse({'code': 502, 'msg': '对接第三方系统超时或失败，请检查网络。'}, status=502)

    except Exception as e:
        # 兜底捕获其它所有不可预见的内部报错
        return JsonResponse({'code': 500, 'msg': f'服务器内部异常: {str(e)}'}, status=500)

def define(request):
    return render(request,'lixiaoyue/define.html')


@login_required
@require_POST
def userdataAccess(request):
    user = request.user

    if getattr(user, 'role', '') != 'undefined':
        return JsonResponse({
            'message': '当前账号已绑定身份，无法重复激活。如需修改请联系管理员。'
        }, status=403)

    try:
        data = json.loads(request.body)

        user_type = data.get('userType')
        name = data.get('name')

        # 基础字段非空校验
        if not user_type or not name:
            return JsonResponse({
                'message': '基础信息（姓名或用户类型）不完整，请检查后重试。'
            },
                status=400
            )

        # 学生验证
        if user_type == 'STU':
            stu_id = data.get('stuID')
            entry_year = data.get('entryYear')
            college = data.get('college')
            major = data.get('major')

            # 校验学生必填项
            if not all([stu_id, entry_year, college, major]):
                return JsonResponse({'message': '学生核心档案信息不完整，请补充。'}, status=400)

            try:
                enrollment_year_int = int(entry_year)
            except ValueError:
                return JsonResponse({'message': '非法的入学年份格式。'}, status=400)

            api = 'api/user/dataAccess'
            api_payload = {
                "email": user.email,
                "nickname": user.email,
                "roleName": user_type,
                "password": user.email,
                "username": user.email
            }
            url = base_url + api

            try:
                response = requests.post(url, json=api_payload, timeout=10)# 加上超时机制
                print(response.json())
                response.raise_for_status()  # 如果是 4xx 或 5xx 会抛出异常
                result = response.json()
                user_id = result['data']['id']

            except Exception as e:
                return JsonResponse({'message': '对接第三方权限系统失败，请稍后重试。'}, status=502)

            with transaction.atomic():
                StudentProfile.objects.update_or_create(
                    user=user,
                    defaults={
                        'student_name': name,
                        'student_id': stu_id,
                        'college': college,
                        'major': major,
                        'enrollment_year': enrollment_year_int,
                        'scode': user_id
                    }
                )

                user.role = 'student'
                user.save()

        elif user_type == 'TEC':
            teacher_id = data.get('teacherID')
            title = data.get('title')
            department = data.get('department')
            invite_code = data.get('inviteCode')

            # 校验教师必填项
            if not all([teacher_id, title, department, invite_code]):
                return JsonResponse({'message': '教师核心档案信息不完整，请补充。'}, status=400)

            VALID_INVITE_CODE = "AI2026TEC"
            if invite_code != VALID_INVITE_CODE:
                return JsonResponse({'message': '教师专属认证邀请码无效或已过期！'}, status=403)

            api = 'api/user/dataAccess/'
            api_payload = {
                "email": user.email,
                "nickname": user.email,
                "roleName": user_type,
                "password": user.email,
                "username": user.email
            }
            url = base_url + api

            try:
                response = requests.post(url, json=api_payload, timeout=10)
                response.raise_for_status()
                result = response.json()
                user_id = result['data']['id']
            except Exception as e:
                # 记录日志: logger.error(f"TEC API Error: {e}")
                return JsonResponse({'message': '对接第三方权限系统失败，请稍后重试。'}, status=502)

            with transaction.atomic():
                TeacherProfile.objects.update_or_create(
                    user=user,
                    defaults={
                        'teacher_name': name,
                        'employee_id': teacher_id,
                        'department': department,
                        'title': title,
                        'scode': user_id
                    }
                )

                # 身份觉醒成功，更新主表状态
                user.role = 'teacher'
                user.save()

            return JsonResponse({'status': 'success', 'message': '教师身份载入成功'}, status=200)

        else:
            return JsonResponse({'message': '检测到非法的身份节点类型。'}, status=400)

        return JsonResponse({
            'status': 'success',
            'message': '身份权限载入成功'
        }, status=200)

    except json.JSONDecodeError:
        # 防止前端发过来的不是标准 JSON 导致后端崩溃
        return JsonResponse({'message': '数据解析异常：非法的JSON格式。'}, status=400)

    except Exception as e:
        # 捕获数据库操作等其他服务器异常，并抛出错误信息
        return JsonResponse({'message': f'服务器建立连接失败，内部异常: {str(e)}'}, status=500)