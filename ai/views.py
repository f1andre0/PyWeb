from django.shortcuts import render
import json
import logging
from django.db import transaction
from django.db.models import F
from django.http import JsonResponse, HttpResponseBadRequest,HttpResponseNotAllowed
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from .models import ChatSession, ChatMessage, ModelProvider
from .tasks import generate_response_task
from .utils import estimate_token_count # 复用之前的工具函数

logger = logging.getLogger(__name__)


def accommodateView(request):
    return render(request,'ai/accommodate.html')

def predictView(request):
    return render(request,'ai/predict.html')


def interview(request):
    return render(request,'ai/interview.html')

def resume(request):
    return render(request,'ai/resume.html')

def career(request):
    return render(request,'ai/career.html')


@login_required
@require_http_methods(["GET", "POST"])
def session_list_view(request):
    """
    URL: /api/sessions/
    GET: 获取会话列表
    POST: 创建新会话
    """
    # Get
    # 获取会话列表
    if request.method == "GET":
        # 按需查找用户历史会话
        sessions = ChatSession.objects.filter(
            user=request.user,
            is_deleted=False
        ).order_by('-updated_at').values('id', 'title', 'updated_at', 'provider__name')

        return JsonResponse({"data": list(sessions)}, status=200)

    # Post
    # 创建新会话
    # 拿到前端传送的Json字符payLoad
    try:
        payload = json.loads(request.body.decode("utf-8"))
    except json.JSONDecodeError:
        return HttpResponseBadRequest("Invalid JSON")

    # 得到当前会话的 title 和 modelProvider
    title = payload.get("title", "").strip() or "新的会话"
    provider_name = payload.get("provider", "qwen")  # 默认为qwen

    # 目前前端尚未传递, 为空, 模型system设定
    system_prompt = payload.get("system_prompt", "").strip()

    # 根据前端给的ProviderName来获取对应的Provider
    try:
        provider = ModelProvider.objects.get(name=provider_name)
    except ModelProvider.DoesNotExist:
        return JsonResponse({"error": f"不支持的模型: {provider_name}"}, status=400)

    # 创建本次对话的session
    try:
        with transaction.atomic():
            # 创建 Session
            session = ChatSession.objects.create(
                user=request.user,
                title=title,
                provider=provider
            )

            # 写入 System Prompt
            if system_prompt:
                ChatMessage.objects.create(
                    session=session,
                    role="system",
                    content=system_prompt,
                    status="completed",
                    input_tokens=estimate_token_count(system_prompt),
                    output_tokens=0
                )

        # 创建成功返回, session相关参数
        return JsonResponse({
            "id": session.id,
            "title": session.title,
            "provider": provider.name,
            "created_at": session.created_at.isoformat(),
            "system_prompt": system_prompt
        }, status=201)

    except Exception as e:
        logger.error(f"创建会话异常: {e}", exc_info=True)
        return JsonResponse({"error": "服务内部错误"}, status=500)


@login_required
@require_http_methods(["GET", "POST", "DELETE"])
def session_detail_view(request, session_id):
    """
    URL: ai/api/sessions/<int:session_id>/messages/
    GET: 获取历史消息
    POST: 发送新消息 (流式生成)
    DELETE: 删除会话
    """
    # 统一获取 Session 对象，复用于 GET/POST/DELETE，避免重复查询
    # 拿到该用户的模型提供商的特定id会话
    try:
        session = ChatSession.objects.select_related('provider').get(
            pk=session_id,
            user=request.user,
            is_deleted=False
        )

    # 未获取错误处理
    except ChatSession.DoesNotExist:
        return JsonResponse({"error": "会话不存在或已删除"}, status=404)

    # 获取所有历史消息 (GET)
    if request.method == "GET":
        messages = ChatMessage.objects.filter(
            session=session
        ).order_by('created_at').values(
            'id', 'role', 'content', 'status', 'created_at'
        )

        return JsonResponse(
            data={
            "session": {"id": session.id, "title": session.title},
            "messages": list(messages)
            },
            status=200
        )

    # 发送消息 (POST)
    elif request.method == "POST":

        # 提取用户输入内容
        try:
            payload = json.loads(request.body.decode("utf-8"))
        except json.JSONDecodeError:
            return HttpResponseBadRequest("Invalid JSON")

        content = payload.get("content", "").strip()

        if not content:
            return JsonResponse({"error": "内容不能为空"}, status=400)

        # 计算输入Token数
        input_tokens = estimate_token_count(content)

        try:
            with transaction.atomic():
                # 保存用户提问
                ChatMessage.objects.create(
                    session=session,
                    role="user",
                    content=content,
                    status="completed",
                    input_tokens=input_tokens,
                    output_tokens=0
                )

                # 创建 AI 占位消息
                assistant_msg = ChatMessage.objects.create(
                    session=session,
                    role="assistant",
                    content="",
                    status="pending",
                    input_tokens=0,
                    output_tokens=0
                )

                # 更新会话状态
                ChatSession.objects.filter(pk=session.pk).update(
                    updated_at=timezone.now(),
                    total_input_tokens=F('total_input_tokens') + input_tokens
                )

                # 提交事务后触发 Celery
                provider_name = session.provider.name if session.provider else "qwen"  # 默认qwen

                transaction.on_commit(
                    lambda: generate_response_task.delay(
                        assistant_message_id=assistant_msg.pk,
                        provider_name=provider_name
                    )
                )

            return JsonResponse({
                "message_id": assistant_msg.pk,
                "status": "queued"
            }, status=201)

        except Exception as e:
            logger.error(f"发送消息异常: {e}", exc_info=True)
            return JsonResponse({"error": "消息发送失败"}, status=500)


    # 删除会话
    elif request.method == "DELETE":
        session.is_deleted = True
        session.save(update_fields=['is_deleted'])
        return JsonResponse({"status": "deleted"}, status=204)
#
#
# import os
# import ast
# import math
# import datetime
# import json
# import numpy as np
# import pandas as pd
# import torch
# import torch.nn.functional as torch_F
# import requests
#
# from django.http import JsonResponse
# from django.views.decorators.csrf import csrf_exempt
# from django.conf import settings
#
# RESOURCE_DIR = os.path.join(settings.BASE_DIR, 'backend')
#
# # 打印路径方便调试，确保服务器启动时能在控制台看到
# print(f"--- [路径检查] 正在尝试加载资源，目录: {RESOURCE_DIR}")
#
# MODEL_PATH = os.path.join(RESOURCE_DIR, 'trained_model_3.pt')
# GRAPH_DATA_PATH = os.path.join(RESOURCE_DIR, 'hetero_data_3.pt')
# CLEAN_CSV_PATH = os.path.join(RESOURCE_DIR, 'clean_jobs_3.csv')
#
# # RAG 配置 (按需填入)
# LLM_API_KEY = ""
# LLM_API_URL = "https://api.deepseek.com/chat/completions"
# LLM_MODEL_NAME = "deepseek-chat"
#
# # 设备配置
# DEVICE = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
# HIDDEN_CHANNELS = 128
# OUT_CHANNELS = 64
# # 定义全局变量
# model = None
# job_embeddings = None
# skill_embeddings = None
# df_clean = None
# job_id_to_idx = {}
# skill_name_to_idx = {}
#
# # 城市坐标库
# CITY_COORDINATES = {
#     "北京": (39.9042, 116.4074), "上海": (31.2304, 121.4737), "广州": (23.1291, 113.2644), "深圳": (22.5431, 114.0579),
#     "杭州": (30.2741, 120.1551), "南京": (32.0603, 118.7969), "苏州": (31.2989, 120.5853), "天津": (39.0842, 117.2009),
#     "武汉": (30.5928, 114.3055), "长沙": (28.2282, 112.9388), "西安": (34.3416, 108.9398), "成都": (30.5728, 104.0668),
#     "重庆": (29.5630, 106.5516), "郑州": (34.7466, 113.6253), "合肥": (31.8206, 117.2272), "济南": (36.6512, 117.1201),
#     "青岛": (36.0671, 120.3826), "福州": (26.0745, 119.2965), "厦门": (24.4798, 118.0894), "宁波": (29.8683, 121.5440),
#     "无锡": (31.4912, 120.3119), "常州": (31.8112, 119.9741), "东莞": (23.0207, 113.7518), "佛山": (23.0215, 113.1214)
# }
#
# try:
#     print("--- [系统启动] 开始初始化 AI 引擎...")
#
#     # 1. 导入模型定义 (尝试从当前包或 backend 包导入)
#     try:
#         from .model import JobRecommenderGNN
#     except ImportError:
#         from backend.model import JobRecommenderGNN
#
#     # 2. 加载 CSV
#     if os.path.exists(CLEAN_CSV_PATH):
#         df_clean = pd.read_csv(CLEAN_CSV_PATH)
#         # 数据清洗
#         df_clean['positionName'] = df_clean['positionName'].fillna('').astype(str)
#
#         # 兼容公司字段
#         if 'company' in df_clean.columns:
#             df_clean['company'] = df_clean['company'].fillna('').astype(str)
#             if 'companyShortName' not in df_clean.columns:
#                 df_clean['companyShortName'] = df_clean['company']
#         elif 'companyShortName' in df_clean.columns:
#             df_clean['companyShortName'] = df_clean['companyShortName'].fillna('').astype(str)
#             if 'company' not in df_clean.columns:
#                 df_clean['company'] = df_clean['companyShortName']
#
#         df_clean['skills_list'] = df_clean['skills'].apply(lambda x: ast.literal_eval(x) if isinstance(x, str) else [])
#
#         # 建立索引
#         df_clean['positionId'] = df_clean['positionId'].astype(str)
#         job_ids = df_clean.drop_duplicates(subset=['positionId'])['positionId'].tolist()
#         job_id_to_idx = {pid: i for i, pid in enumerate(job_ids)}
#         all_skills = sorted(list(set(skill for sublist in df_clean['skills_list'] for skill in sublist)))
#         skill_name_to_idx = {skill: i for i, skill in enumerate(all_skills)}
#     else:
#         print(f"❌ 错误: 找不到 CSV 文件: {CLEAN_CSV_PATH}")
#
#     # 3. 加载图数据和模型
#     if os.path.exists(GRAPH_DATA_PATH) and os.path.exists(MODEL_PATH):
#         try:
#             data = torch.load(GRAPH_DATA_PATH, map_location=DEVICE, weights_only=False)
#         except TypeError:
#             data = torch.load(GRAPH_DATA_PATH, map_location=DEVICE)
#
#         num_nodes_dict = {
#             'job': data['job'].num_nodes,
#             'city': data['city'].num_nodes,
#             'skill': data['skill'].num_nodes
#         }
#
#         model = JobRecommenderGNN(HIDDEN_CHANNELS, OUT_CHANNELS, num_nodes_dict).to(DEVICE)
#         model.load_state_dict(torch.load(MODEL_PATH, map_location=DEVICE))
#         model.eval()
#
#         # 预计算向量
#         with torch.no_grad():
#             node_embeddings, _ = model(data)
#             job_embeddings = node_embeddings['job'].cpu()
#             skill_embeddings = node_embeddings['skill'].cpu()
#
#         print("--- ✅ AI 资源加载成功 ---")
#     else:
#         print(f"❌ 错误: 找不到模型或图数据文件 (.pt)")
#
# except Exception as e:
#     print(f"❌ 初始化严重失败: {e}")
#     import traceback
#
#     traceback.print_exc()
#
# def calculate_distance(city1, city2):
#     if city1 not in CITY_COORDINATES or city2 not in CITY_COORDINATES: return 99999.0
#     lat1, lon1 = map(math.radians, CITY_COORDINATES[city1])
#     lat2, lon2 = map(math.radians, CITY_COORDINATES[city2])
#     a = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
#     return 2 * math.asin(math.sqrt(a)) * 6371
#
#
# def get_recommendations_logic(profile, city, top_k=5):
#     # 安全检查
#     if df_clean is None or model is None:
#         return [], "服务未就绪：模型或数据文件加载失败"
#
#     role = profile.get('role', '')
#     raw_skills = profile.get('skills', [])
#     preferences = profile.get('preferences', [])
#
#     # 技能映射
#     skill_alias = {
#         "Spring Family (Spring Boot/Cloud)": ["Spring", "SpringBoot", "Spring Cloud"],
#         "JavaScript/TypeScript": ["JavaScript", "JS", "TypeScript"],
#         "Vue.js": ["Vue", "Vuejs"], "React.js": ["React"], "Node.js": ["Node"],
#         "PyTorch / TensorFlow": ["PyTorch", "TensorFlow", "深度学习"],
#         "大数据技术 (Hadoop/Spark/Flink)": ["Hadoop", "Spark", "Flink", "大数据"],
#         "Docker / Kubernetes": ["Docker", "K8s", "Kubernetes", "Linux"],
#         "Go": ["Go", "Golang"], "C++": ["C++", "C语言"], "Java": ["Java", "J2EE"],
#         "MySQL": ["MySQL", "SQL", "数据库"]
#     }
#
#     explicit_skills = set()
#     for s in raw_skills:
#         if s in skill_alias:
#             for alias in skill_alias[s]: explicit_skills.add(alias)
#         else:
#             explicit_skills.add(s)
#
#     # 计算用户向量
#     user_embedding = None
#     valid_idxs = [skill_name_to_idx[s] for s in explicit_skills if s in skill_name_to_idx]
#     if valid_idxs and skill_embeddings is not None:
#         user_embedding = skill_embeddings[valid_idxs].mean(dim=0)
#
#     # 城市筛选
#     candidates = df_clean.copy()
#     fallback_msg, search_scope = "", city if city else "全国"
#
#     if city:
#         candidates = df_clean[df_clean['city'] == city].copy()
#         if candidates.empty and city in CITY_COORDINATES:
#             nearby = [c for c in CITY_COORDINATES if c != city and calculate_distance(city, c) < 400]
#             if nearby:
#                 candidates = df_clean[df_clean['city'].isin(nearby)].copy()
#                 fallback_msg = f"抱歉，{city} 暂无岗位，为您推荐周边 ({'/'.join(nearby[:2])})..."
#                 search_scope = "周边地区"
#         if candidates.empty:
#             candidates = df_clean.copy()
#             fallback_msg = f"抱歉，{city} 暂无数据，已扩展至全国。"
#             search_scope = "全国范围"
#
#     # 关键词打分
#     role_kws = [role]
#     if "工程师" in role: role_kws.append(role.replace("工程师", ""))
#
#     def calc_score(row):
#         score = 0
#         p_name = str(row['positionName']).lower()
#         for kw in role_kws:
#             if kw.lower() in p_name: score += 100; break
#         score += len(explicit_skills & set(row['skills_list'])) * 10
#
#         # AI 相似度加分
#         if user_embedding is not None and str(row['positionId']) in job_id_to_idx:
#             idx = job_id_to_idx[str(row['positionId'])]
#             sim = torch_F.cosine_similarity(user_embedding.unsqueeze(0), job_embeddings[idx].unsqueeze(0)).item()
#             if sim > 0: score += sim * 50
#         return score
#
#     candidates['score'] = candidates.apply(calc_score, axis=1)
#     candidates = candidates[candidates['score'] > 0].sort_values('score', ascending=False)
#
#     final_recs = candidates.head(100).to_dict('records')
#
#     # 偏好过滤
#     if "稳定的大公司平台" in preferences:
#         big = [j for j in final_recs if
#                j.get('companySize') in ['10000人以上', '1000-9999人', '2000人以上', '500-2000人'] or j.get(
#                    'companyStage') in ['上市公司', '已上市', 'D轮及以上']]
#         if len(big) >= top_k: final_recs = big
#     elif "灵活自由的初创团队氛围" in preferences:
#         startup = [j for j in final_recs if j.get('companyStage') in ['天使轮', 'A轮', 'B轮', '未融资']]
#         if len(startup) >= top_k: final_recs = startup
#
#     res = []
#     seen = set()
#     for job in final_recs:
#         c = job.get('company') or job.get('companyShortName') or '未知公司'
#         if c not in seen:
#             seen.add(c)
#             res.append({
#                 "title": job['positionName'],
#                 "company": c,
#                 "salary": f"{job['salary']:.1f}k" if isinstance(job['salary'], (int, float)) else str(job['salary']),
#                 "city": job['city'],
#                 "url": f"/jobs/{job['positionId']}"
#             })
#         if len(res) >= top_k: break
#
#     return res, f"{fallback_msg}为您在 {search_scope} 找到 {len(res)} 个精选岗位"
#
#
# def logic_predict_salary(role, city):
#     if df_clean is None:
#         return {"xAxis": [], "yAxis": [], "base_salary": 0}
#
#     mask = df_clean['positionName'].astype(str).str.contains(role, case=False, na=False)
#     matched = df_clean[mask & (df_clean['city'] == city)]
#     correction = 1.0
#     if len(matched) < 3:
#         matched = df_clean[mask]
#         correction = 0.85
#
#     base = matched['salary'].median() * correction if not matched.empty else 12.0
#     if pd.isna(base): base = 12.0
#
#     params = [0.03, 0.01]
#     if any(x in role for x in ['AI', '算法', '大模型']):
#         params = [0.15, 0.08]
#     elif any(x in role for x in ['Java', '后端', '架构']):
#         params = [0.06, 0.02]
#
#     years, salaries = [], []
#     curr = base
#     curr_year = datetime.datetime.now().year
#
#     for i in range(5):
#         rate = params[0] + np.random.normal(0, params[1])
#         if curr > 40: rate *= 0.7
#         curr *= (1 + rate)
#         years.append(str(curr_year + i))
#         salaries.append(round(curr, 1))
#
#     return {"xAxis": years, "yAxis": salaries, "base_salary": base}
#
# @csrf_exempt
# def recommend_endpoint(request):
#     """ POST /api/recommend """
#     if request.method == 'POST':
#         try:
#             data = json.loads(request.body)
#             jobs, msg = get_recommendations_logic(data.get('profile', {}), data.get('city'), top_k=5)
#             return JsonResponse({"jobs": jobs, "message": msg})
#         except Exception as e:
#             return JsonResponse({"error": str(e)}, status=500)
#     return JsonResponse({"error": "Method not allowed"}, status=405)
#
#
# @csrf_exempt
# def predict_salary_endpoint(request):
#     """ POST /api/predict_salary """
#     if request.method == 'POST':
#         try:
#             data = json.loads(request.body)
#             res = logic_predict_salary(data.get('role'), data.get('city'))
#             return JsonResponse({
#                 "chart_data": {"xAxis": res['xAxis'], "yAxis": res['yAxis'], "label": f"{data.get('role')} 趋势"},
#                 "base_salary": res['base_salary'],
#                 "analysis": "基于市场大数据的智能预测模型"
#             })
#         except Exception as e:
#             return JsonResponse({"error": str(e)}, status=500)
#     return JsonResponse({"error": "Method not allowed"}, status=405)
#
#
# @csrf_exempt
# def ai_analysis_endpoint(request):
#     """ POST /api/ai_analysis """
#     if request.method == 'POST':
#         try:
#             data = json.loads(request.body)
#             city = data.get('city', '')
#             role = data.get('profile', {}).get('role', '')
#
#             jobs, _ = get_recommendations_logic(data['profile'], city, top_k=5)
#             pred = logic_predict_salary(role, city)
#
#             job_txt = "\n".join([f"- {j['company']} ({j['city']}): {j['title']} [薪资:{j['salary']}]" for j in jobs])
#             prompt = (
#                 f"用户画像: {role} @ {city}, 技能:{data['profile'].get('skills')}, 偏好:{data['profile'].get('preferences')}\n"
#                 f"【推荐岗位】\n{job_txt}\n"
#                 f"【薪资预测】未来5年: {pred['yAxis']}k\n"
#                 f"请生成200字职业建议。"
#             )
#
#             content = ""
#             if LLM_API_KEY:
#                 try:
#                     resp = requests.post(
#                         LLM_API_URL,
#                         json={"model": LLM_MODEL_NAME, "messages": [{"role": "user", "content": prompt}]},
#                         headers={"Authorization": f"Bearer {LLM_API_KEY}"},
#                         timeout=10
#                     )
#                     if resp.status_code == 200:
#                         content = resp.json()['choices'][0]['message']['content']
#                 except:
#                     pass
#
#             if not content:
#                 c_names = "、".join([j['company'] for j in jobs[:3]])
#                 content = (
#                     f"【市场洞察】\n根据系统分析，{city} 的 {role} 岗位需求稳健。为您精选了 **{c_names}** 等 {len(jobs)} 个优质岗位，"
#                     f"起薪约 {pred['base_salary']:.1f}k，非常有竞争力。\n\n"
#                     f"【发展建议】\n薪资预测显示未来5年该赛道将保持增长态势。建议优先选择技术氛围浓厚的团队，"
#                     f"深耕核心技能，以获取更高的议价权。"
#                 )
#
#             return JsonResponse({
#                 "analysis": content,
#                 "source": "Real_LLM" if LLM_API_KEY and "Error" not in content else "System_Simulation"
#             })
#         except Exception as e:
#             return JsonResponse({"error": str(e)}, status=500)
#     return JsonResponse({"error": "Method not allowed"}, status=405)