from django.http import HttpResponse
import re
import pandas as pd
from django.shortcuts import render
from django.http import JsonResponse
from .models import jobPosition
from accounts.models import Favorite
from collections import Counter
from django.db.models import Q
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST,require_GET
from django_ratelimit.decorators import ratelimit
from django.core.paginator import PageNotAnInteger
import math


# Create your views here.


def test(requset):
    positionLabelQuerySet = jobPosition.objects.all().values_list("positionLabel")
    return HttpResponse(positionLabelQuerySet)

def salaryAnalysisView(request):
    """渲染薪资分析页面的 HTML"""
    return render(request, 'visualization/salary.html')

def salaryDataApi(request):
    # 1. 获取筛选参数
    city_filter = request.GET.get('city', 'all')
    edu_filter = request.GET.get('edu', 'all')
    keyword = request.GET.get('q', '')

    # 2. 基础查询集 (只取有薪资的数据)
    # 注意：这里我们多取几个字段用于新的图表
    queryset = jobPosition.objects.filter(salary__isnull=False).values(
        'salary', 'city', 'workExperience', 'education', 'positionName', 'companyShortName'
    )

    # 3. 应用筛选逻辑
    if city_filter != 'all':
        queryset = queryset.filter(city__contains=city_filter)

    if edu_filter != 'all':
        queryset = queryset.filter(education__contains=edu_filter)

    if keyword:
        queryset = queryset.filter(positionName__icontains=keyword)

    # 如果筛选后没数据
    if not queryset.exists():
        return JsonResponse({'error': 'No data'}, status=200)

    # 4. Pandas 处理 (保持之前的清洗逻辑，略微优化)
    df = pd.DataFrame(list(queryset))

    def parse_salary(val):
        if not isinstance(val, str): return None
        if '面议' in val: return None
        match = re.search(r'(\d+)[kK]-(\d+)[kK]', val, re.IGNORECASE)
        if match:
            low = int(match.group(1)) * 1000
            high = int(match.group(2)) * 1000
            return (low + high) / 2
        return None

    df['avg_money'] = df['salary'].apply(parse_salary)
    df_clean = df.dropna(subset=['avg_money']).copy()

    if df_clean.empty:
        return JsonResponse({'error': 'No valid salary data after cleaning'}, status=200)

    # --- 生成图表数据 ---

    # KPI
    stats = {
        'avg': int(df_clean['avg_money'].mean()),
        'median': int(df_clean['avg_money'].median()),
        'max': int(df_clean['avg_money'].max()),
        'count': len(df_clean)
    }

    # 图表1: 薪资分布
    bins = [0, 10000, 15000, 20000, 30000, 40000, 50000, 1000000]
    labels = ['<10k', '10-15k', '15-20k', '20-30k', '30-40k', '40-50k', '>50k']
    salary_counts = pd.cut(df_clean['avg_money'], bins=bins, labels=labels).value_counts().sort_index()
    dist_chart = {'categories': salary_counts.index.tolist(), 'values': salary_counts.values.tolist()}

    # 图表2: 城市排行 (如果选了特定城市，这个图意义不大，可以变成公司排行)
    if city_filter != 'all':
        # 如果选了城市，就看该城市的“公司”排行
        top_group = df_clean.groupby('companyShortName')['avg_money'].mean().sort_values(ascending=False).head(10)
        rank_title = "高薪公司 TOP10"
    else:
        # 否则看城市排行
        top_group = df_clean.groupby('city')['avg_money'].mean().sort_values(ascending=False).head(10)
        rank_title = "高薪城市 TOP10"

    rank_chart = {
        'title': rank_title,
        'categories': top_group.index.tolist(),
        'values': [int(x) for x in top_group.values]
    }

    # 图表3: 经验趋势
    exp_order = ['经验不限', '应届毕业生', '1年以下', '1-3年', '3-5年', '5-10年', '10年以上']
    # 简单的排序逻辑，实际生产中需更严谨的 mapping
    exp_salary = df_clean.groupby('workExperience')['avg_money'].mean().reindex(exp_order).dropna()
    exp_chart = {'categories': exp_salary.index.tolist(), 'values': [int(x) for x in exp_salary.values]}

    # 图表4: 学历雷达图 (新增，填充左侧空间)
    edu_salary = df_clean.groupby('education')['avg_money'].mean()
    radar_chart = {
        'indicator': [{'name': k, 'max': 60000} for k in edu_salary.index], # 假设最大60k
        'values': [int(x) for x in edu_salary.values]
    }

    return JsonResponse({
        'stats': stats,
        'dist_chart': dist_chart,
        'rank_chart': rank_chart,
        'exp_chart': exp_chart,
        'radar_chart': radar_chart
    })


def welfareAnalysisView(request):
    """渲染福利词云页面"""
    return render(request, 'visualization/welfareWordCloud.html')


def welfareDataApi(request):
    """
        福利数据接口 (基于 positionAdvantage 字段)
        """
    # 1. 获取筛选参数
    city_filter = request.GET.get('city', 'all')
    edu_filter = request.GET.get('edu', 'all')
    keyword = request.GET.get('q', '')

    # 2. 基础查询 (只取 positionAdvantage 和筛选所需字段，提高性能)
    # values_list(flat=True) 可以直接拿到列表，省去字典取值的步骤，但为了后续筛选，我们还是用 values
    queryset = jobPosition.objects.filter(positionAdvantage__isnull=False).exclude(positionAdvantage='')

    # 3. 应用筛选
    if city_filter != 'all':
        queryset = queryset.filter(city__contains=city_filter)

    if edu_filter != 'all':
        queryset = queryset.filter(education__contains=edu_filter)

    if keyword:
        queryset = queryset.filter(positionName__icontains=keyword)

    # 如果没有数据
    if not queryset.exists():
        return JsonResponse({'error': 'No data'}, status=200)

    # 4. 数据清洗与分词
    # positionAdvantage 通常格式为: "五险一金 绩效奖金 带薪年假" 或 "五险一金,双休"
    raw_data = list(queryset.values_list('positionAdvantage', flat=True))

    all_tags = []

    # 定义要过滤的无意义词汇
    stop_words = {'职位', '优势', '福利', '待遇', '及', '的', '等', '无', 'null', 'None'}

    for text in raw_data:
        if not text:
            continue

        # 使用正则分割：匹配 中文逗号，英文逗号，空格，分号
        # re.split 返回一个列表
        tags = re.split(r'[,\s，、；;]+', str(text))

        for t in tags:
            t = t.strip()
            # 过滤掉过短的词(1个字通常无意义)或停用词
            if len(t) > 1 and t not in stop_words:
                all_tags.append(t)

    # 5. 统计词频
    total_count = len(all_tags)
    if total_count == 0:
        return JsonResponse({'error': 'No valid tags parsed'}, status=200)

    counter = Counter(all_tags)

    # 6. 生成 ECharts WordCloud 所需格式
    # 取 Top 100 用于词云
    cloud_data = [{'name': k, 'value': v} for k, v in counter.most_common(100)]

    # 取 Top 10 用于右侧排行榜
    top_rank = [{'name': k, 'value': v} for k, v in counter.most_common(10)]

    return JsonResponse({
        'cloud_data': cloud_data,
        'top_rank': top_rank,
        'total_count': total_count
    })


def enterpriseAnalysisView(request):
    """渲染企业情况分析页面"""
    return render(request, 'visualization/enterprise.html')


def enterpriseDataApi(request):
    city_filter = request.GET.get('city', 'all')
    keyword = request.GET.get('q', '')

    # 1. 基础查询
    queryset = jobPosition.objects.all().values(
        'companyShortName', 'companyStage', 'companySize',
        'companyField', 'city', 'companyUrl'
    )

    # 2. 筛选逻辑升级
    if city_filter != 'all':
        queryset = queryset.filter(city__contains=city_filter)

    if keyword:
        # [修改点] 使用 Q 对象实现多字段模糊搜索
        # 用户输入 "杭州"，既能在 city 字段匹配，也能在 companyName 匹配 (如果公司名带杭州)
        queryset = queryset.filter(
            Q(companyShortName__icontains=keyword) |
            Q(companyField__icontains=keyword) |
            Q(city__icontains=keyword)  # <--- 新增：支持搜索地区
        )

    df = pd.DataFrame(list(queryset))
    if df.empty: return JsonResponse({'error': 'No data'}, status=200)

    # 3. 去重
    df_company = df.drop_duplicates(subset=['companyShortName']).copy()
    total_companies = len(df_company)

    # --- [组件1] 旭日图 ---
    sunburst_data = []
    valid_stages = df_company[df_company['companyStage'].notna() & (df_company['companyStage'] != '')]
    stage_groups = valid_stages.groupby('companyStage')
    for stage, group in stage_groups:
        size_children = []
        size_counts = group['companySize'].value_counts()
        for size, count in size_counts.items():
            if size and size != 'None':
                size_children.append({'name': size, 'value': int(count)})
        if size_children:
            sunburst_data.append({'name': stage, 'children': size_children})

    # --- [组件2] 融资活力 ---
    stage_stats = []
    if 'companyStage' in df_company.columns:
        s_counts = df_company['companyStage'].value_counts().head(7)
        for k, v in s_counts.items():
            if k and k != 'None':
                percent = round((v / total_companies) * 100, 1)
                stage_stats.append({'name': k, 'count': int(v), 'percent': percent})

    # --- [组件3] 力导向图 ---
    top_cities = df_company['city'].value_counts().head(5).index.tolist()
    all_fields = []
    for f in df_company['companyField'].dropna():
        parts = re.split(r'[,\s，|、]+', str(f))
        all_fields.extend([p.strip() for p in parts if p.strip()])
    top_fields = [x[0] for x in Counter(all_fields).most_common(10)]

    nodes = [{'name': c, 'category': 0, 'symbolSize': 45, 'draggable': True, 'value': 100} for c in top_cities]
    nodes += [{'name': f, 'category': 1, 'symbolSize': 25, 'draggable': True, 'value': 50} for f in top_fields]

    link_counts = Counter()
    for _, row in df_company.iterrows():
        c_name = row['city']
        matched_city = next((tc for tc in top_cities if tc in str(c_name)), None)
        if matched_city and row['companyField']:
            fs = re.split(r'[,\s，|、]+', str(row['companyField']))
            for f in fs:
                if f.strip() in top_fields:
                    link_counts[(matched_city, f.strip())] += 1

    links = [{'source': s, 'target': t, 'value': v} for (s, t), v in link_counts.items()]

    # --- [组件4] 列表 ---
    company_list = df_company[['companyShortName', 'companyStage', 'companyField', 'city', 'companyUrl']].head(30).fillna('').to_dict('records')

    return JsonResponse({
        'kpi': {'total': total_companies},
        'sunburst_data': sunburst_data,
        'stage_stats': stage_stats,
        'graph': {'nodes': nodes, 'links': links},
        'company_list': company_list
    })


def cityTypeView(request):
    return render(request, 'visualization/urbanType.html')


def cityTypeApi(request):
    keyword = request.GET.get('q', '')

    # 1. 基础查询
    queryset = jobPosition.objects.filter(salary__isnull=False).values(
        'city', 'salary', 'education', 'companyField'
    )
    if keyword:
        queryset = queryset.filter(city__icontains=keyword)

    df = pd.DataFrame(list(queryset))
    if df.empty: return JsonResponse({'error': 'No data'}, status=200)

    # 2. 薪资清洗
    def parse_salary(val):
        if not isinstance(val, str) or '面议' in val: return None
        match = re.search(r'(\d+)[kK]-(\d+)[kK]', val, re.IGNORECASE)
        if match:
            return (int(match.group(1)) + int(match.group(2))) / 2 * 1000
        return None

    df['avg_money'] = df['salary'].apply(parse_salary)
    df = df.dropna(subset=['avg_money'])

    # 3. 聚合计算
    city_stats = df.groupby('city').agg({
        'avg_money': 'mean',
        'city': 'count',
        'education': lambda x: x.mode()[0] if not x.mode().empty else '不限',
        'companyField': lambda x: x.mode()[0] if not x.mode().empty else '综合'
    }).rename(columns={'city': 'job_count'}).reset_index()

    # 过滤掉极小样本
    city_stats = city_stats[city_stats['job_count'] > 3]

    if city_stats.empty: return JsonResponse({'error': 'Not enough data'}, status=200)

    # --- [新] 生成左侧排行榜数据 ---
    # Top 5 高薪城市
    top_salary_list = city_stats.sort_values('avg_money', ascending=False).head(5)[['city', 'avg_money']].to_dict('records')
    # Top 5 热门城市 (职位多)
    top_hot_list = city_stats.sort_values('job_count', ascending=False).head(5)[['city', 'job_count']].to_dict('records')

    # 4. 生成散点图数据
    scatter_data = []
    for _, row in city_stats.iterrows():
        scatter_data.append({
            'name': row['city'],
            'value': [
                int(row['job_count']),   # X
                int(row['avg_money']),   # Y
                int(row['job_count']),   # Size
                row['companyField'],
                row['education']
            ]
        })

    # 5. 生成学历分布堆叠图数据 (Top 5 热门城市)
    top_5_cities_names = [item['city'] for item in top_hot_list]
    df_top5 = df[df['city'].isin(top_5_cities_names)]

    edu_crosstab = pd.crosstab(df_top5['city'], df_top5['education'])
    edu_crosstab = edu_crosstab.div(edu_crosstab.sum(axis=1), axis=0) * 100

    edu_chart = {
        'cities': edu_crosstab.index.tolist(),
        'series': []
    }
    # 确保图例顺序一致，提升视觉体验
    desired_order = ['不限', '大专', '本科', '硕士', '博士']
    existing_cols = [col for col in desired_order if col in edu_crosstab.columns]

    for col in existing_cols:
        edu_chart['series'].append({
            'name': col,
            'data': [round(x, 1) for x in edu_crosstab[col].values]
        })

    # 6. KPI
    avg_salary_market = int(df['avg_money'].mean())

    return JsonResponse({
        'kpi': {'avg_salary_market': avg_salary_market},
        'scatter_data': scatter_data,
        'edu_chart': edu_chart,
        'top_salary_list': top_salary_list, # 新增
        'top_hot_list': top_hot_list        # 新增
    })


def education_lens_view(request):
    return render(request, 'visualization/educationalBackgroundDistribution.html')


def parse_salary_str(salary_str):
    """
    将 '10k-20k' 或 '10k-20k·14薪' 转换为平均月薪数值 (int)
    如果解析失败，返回 0
    """
    if not salary_str:
        return 0

    # 统一转小写，处理 'K'/'k'
    s = salary_str.lower()

    # 正则匹配 "数字k-数字k"
    match = re.search(r'(\d+)k-(\d+)k', s)
    if match:
        low = int(match.group(1)) * 1000
        high = int(match.group(2)) * 1000
        return (low + high) / 2

    # 处理只有 "10k" 这种情况 (较少见但可能有)
    match_single = re.search(r'(\d+)k', s)
    if match_single:
        return int(match_single.group(1)) * 1000

    return 0


# --- 2. 数据接口 (核心) ---
def education_stats_api(request):
    """
    适配 MongoDB 的学历分析接口
    """
    city_filter = request.GET.get('city', '')
    industry_filter = request.GET.get('industry', '')
    keyword = request.GET.get('q', '')

    # 1. 基础查询集
    # 使用 only 优化 MongoDB 查询性能，只取需要的字段
    queryset = jobPosition.objects.all().only(
        'education', 'salary', 'city', 'companyField', 'created_at', 'id'
    )

    if keyword:
        # 模糊匹配职位名称 (positionName)
        # 如果你想搜公司名也可以加上: Q(positionName__contains=keyword) | Q(companyShortName__contains=keyword)
        queryset = queryset.filter(positionName__contains=keyword)

    # 2. 应用筛选
    if city_filter and '全国' not in city_filter:
        queryset = queryset.filter(city__contains=city_filter)

    if industry_filter and '全行业' not in industry_filter:
        # 使用 companyField 作为行业过滤字段
        queryset = queryset.filter(companyField__contains=industry_filter)

    # --- A. 数据预处理 (Python 内存计算) ---
    # 由于 salary 是字符串，且 MongoDB 连接器可能不支持复杂的字符串转数字聚合，
    # 我们把必要数据拉到内存处理 (假设数据量在 10万级以内，Python 处理很快)

    raw_data = list(queryset.values('education', 'salary', 'created_at'))
    total_count = len(raw_data) if len(raw_data) > 0 else 1

    # 初始化统计容器
    edu_stats = {}  # {'本科': {'count': 0, 'total_salary': 0}, ...}
    trend_stats = {}  # {'2023-10': {'本科': 0, '硕士': 0}}

    for item in raw_data:
        edu = item.get('education', '不限') or '不限'
        sal_str = item.get('salary', '')
        created_at = item.get('created_at')

        # 1. 统计数量和薪资
        if edu not in edu_stats:
            edu_stats[edu] = {'count': 0, 'total_salary': 0, 'valid_salary_count': 0}

        edu_stats[edu]['count'] += 1

        # 解析薪资
        money = parse_salary_str(sal_str)
        if money > 0:
            edu_stats[edu]['total_salary'] += money
            edu_stats[edu]['valid_salary_count'] += 1

        # 2. 统计趋势 (按月)
        if created_at:
            month_str = created_at.strftime('%Y-%m')
            if month_str not in trend_stats:
                trend_stats[month_str] = {'本科': 0, '硕士': 0}

            # 只记录我们关心的趋势
            if '本科' in edu:
                trend_stats[month_str]['本科'] += 1
            elif '硕士' in edu:
                trend_stats[month_str]['硕士'] += 1

    # --- B. 计算 KPI ---
    count_bach = edu_stats.get('本科', {}).get('count', 0)
    count_master = edu_stats.get('硕士', {}).get('count', 0)
    count_phd = edu_stats.get('博士', {}).get('count', 0)

    # 模糊匹配 (有些写 "研究生" 包含硕士博士)
    # 这里做简单处理，你也可以根据实际数据清洗

    bachelor_ratio = (count_bach / total_count) * 100
    master_phd_ratio = ((count_master + count_phd) / total_count) * 100

    # 估算平均受教育年限
    weighted_years = 0
    for edu, data in edu_stats.items():
        c = data['count']
        if '博士' in edu:
            weighted_years += c * 22
        elif '硕士' in edu:
            weighted_years += c * 19
        elif '本科' in edu:
            weighted_years += c * 16
        elif '大专' in edu:
            weighted_years += c * 15
        else:
            weighted_years += c * 12  # 其他/不限

    avg_years = weighted_years / total_count

    # --- C. 构建玫瑰图数据 ---
    rose_data = []
    color_map = {
        '本科': '#6366f1', '硕士': '#f59e0b', '大专': '#10b981',
        '博士': '#f43f5e', '不限': '#cbd5e1'
    }

    for edu, data in edu_stats.items():
        # 只展示主要学历，过滤掉极少数的脏数据
        if data['count'] > 0:
            rose_data.append({
                'name': edu,
                'value': data['count'],
                'itemStyle': {'color': color_map.get(edu, '#94a3b8')}  # 默认灰色
            })

    rose_data.sort(key=lambda x: x['value'], reverse=True)

    # --- D. 计算薪资溢价 ---
    # 计算各学历平均薪资
    avg_salary_map = {}
    for edu, data in edu_stats.items():
        if data['valid_salary_count'] > 0:
            avg_salary_map[edu] = int(data['total_salary'] / data['valid_salary_count'])
        else:
            avg_salary_map[edu] = 0

    base_salary = avg_salary_map.get('本科', 0)
    if base_salary == 0: base_salary = 1  # 防除零

    premium_list = []
    target_edus = ['博士', '硕士', '本科', '大专']  # 固定展示顺序
    edu_colors = {'博士': 'rose', '硕士': 'amber', '本科': 'indigo', '大专': 'emerald'}

    for edu in target_edus:
        val = avg_salary_map.get(edu, 0)
        if val > 0:  # 只有当该学历有薪资数据时才显示
            diff = ((val - base_salary) / base_salary) * 100
            diff_str = f"+{diff:.1f}%" if diff > 0 else f"{diff:.1f}%"
            if edu == '本科': diff_str = "基准"

            premium_list.append({
                'label': edu,
                'value': val,
                'value_str': f"¥{val:,}",
                'diff': diff_str,
                'color_key': edu_colors.get(edu, 'slate')
            })

    # --- E. 趋势图数据 ---
    sorted_months = sorted(trend_stats.keys())[-6:]  # 取最近6个月

    trend_series_bach = []
    trend_series_master = []

    for m in sorted_months:
        # 使用 .get 默认取 0，防止 KeyError
        data_dict = trend_stats.get(m, {})
        trend_series_bach.append(data_dict.get('本科', 0))
        trend_series_master.append(data_dict.get('硕士', 0))

    # --- 返回 JSON (修正版) ---
    return JsonResponse({
        'total_count': total_count,
        'kpi': {
            'bachelor_ratio': f"{bachelor_ratio:.1f}",
            'master_ratio': f"{master_phd_ratio:.1f}",
            'avg_years': f"{avg_years:.1f}"
        },
        'rose_chart': rose_data,
        'salary_premium': premium_list,
        'trend_chart': {
            'months': sorted_months,
            'series': [
                {'name': '本科需求', 'data': trend_series_bach},
                {'name': '硕士需求', 'data': trend_series_master}
            ]
        }
    })

def jobList(request):
    return render(request, 'jobs/job_list.html')


DEFAULT_PAGE_SIZE = 20
from pymongo.errors import OperationFailure
from django.core.paginator import Paginator, EmptyPage

def job_list(request):
    keyword = request.GET.get("keyword", "").strip()
    city = request.GET.get("city", "").strip()
    education = request.GET.get("education", "").strip()
    page = request.GET.get("page", "1")
    page_size = DEFAULT_PAGE_SIZE

    try:
        jobs = jobPosition.objects.all()
    except OperationFailure as e:
        return JsonResponse({"error": "DB error", "detail": str(e)}, status=500)

    # 搜索条件优化：多字段模糊查询
    if keyword:
        jobs = jobs.filter(
            Q(positionName__icontains=keyword) |
            Q(companyShortName__icontains=keyword) |
            Q(positionType__icontains=keyword)
        )

    if education:
        jobs = jobs.filter(
            Q(education__icontains=education)
        )

    if city:
        jobs = jobs.filter(city__icontains=city)

    paginator = Paginator(jobs, page_size)

    # 尝试获取页对象
    try:
        page_obj = paginator.page(page)
    except EmptyPage:
        page_obj = paginator.page(paginator.num_pages)

    # 收藏: 只执行一次 MySQL 查询
    favorite_ids = set()
    if request.user.is_authenticated:
        favorite_ids = set(
            Favorite.objects.filter(user=request.user).values_list("job_id", flat=True)
        )

        favorite_ids = {str(fid) for fid in favorite_ids}

    return JsonResponse({
        "total": paginator.count,
        "page": page_obj.number,  # 当前页码,
        "num_pages": paginator.num_pages,
        "data": [
            {
                "id": str(job.id),
                "positionName": job.positionName,
                "positionDetailUrl": job.positionDetailUrl,
                "positionAdvantage": job.positionAdvantage,
                "positionLabel": job.positionLabel,
                "salary": job.salary,
                "salaryMonth": job.salaryMonth,
                "city": job.city,
                "district": job.district,
                "workExperience": job.workExperience,
                "jobNature": job.jobNature,
                "education": job.education,
                "companyShortName": job.companyShortName,
                "companyFullName ": job.companyFullName,
                "companyLogourl": job.companyLogourl,
                "companyUrl": job.companyUrl,
                "companySize": job.companySize,
                "companyField": job.companyField,
                "companyStage": job.companyStage,
                "is_favorite": str(job.id) in favorite_ids,
            }
            for job in page_obj
        ]
    })


@ratelimit(key="user", rate="20/m", block=True)
@require_POST
@login_required
def toggle_favorite(request, job_id):
    job_id = str(job_id)

    obj, created = Favorite.objects.get_or_create(
        user=request.user,
        job_id=job_id
    )
    if not created:
        obj.delete()
        status = "removed"
    else:
        status = "added"

    return JsonResponse({
        "code": 200,
        "msg": "success",
        "data": {
            "status": status  # 告诉前端是添加还是取消了
        }
    })

@require_GET
@login_required
@require_GET
@login_required
def favorite_jobs(request):
    """
    收藏页接口，使用 Django Paginator 分页
    """
    user = request.user

    # --- 查询参数 ---
    page = request.GET.get('page', 1)
    page_size = int(request.GET.get('page_size', 10))

    # --- 获取用户收藏对象 ---
    favorite_objs = Favorite.objects.filter(user=user).order_by('-created_at')
    paginator = Paginator(favorite_objs, page_size)

    try:
        favorite_page = paginator.page(page)
    except PageNotAnInteger:
        favorite_page = paginator.page(1)
    except EmptyPage:
        favorite_page = paginator.page(paginator.num_pages)

    # --- 获取对应 MongoDB 职位 ---
    job_ids = [f.job_id for f in favorite_page]
    jobs = jobPosition.objects.filter(id__in=job_ids)

    # --- 构造返回 JSON ---
    job_list = []
    jobs_dict = {str(job.id): job for job in jobs}  # 提高查找效率
    for fav in favorite_page:
        job = jobs_dict.get(fav.job_id)
        if job:
            job_list.append({
                "id": str(job.id),
                "positionName": job.positionName,
                "positionDetailUrl": job.positionDetailUrl,
                "positionAdvantage": job.positionAdvantage,
                "positionLabel": job.positionLabel,
                "salary": job.salary,
                "salaryMonth": job.salaryMonth,
                "city": job.city,
                "district": job.district,
                "workExperience": job.workExperience,
                "jobNature": job.jobNature,
                "education": job.education,
                "companyShortName": job.companyShortName,
                "companyFullName": job.companyFullName,
                "companyLogourl": job.companyLogourl,
                "companyUrl": job.companyUrl,
                "companySize": job.companySize,
                "companyField": job.companyField,
                "companyStage": job.companyStage,
                "is_favorite": True
            })

    return JsonResponse({
        "page": favorite_page.number,
        "page_size": page_size,
        "total_pages": paginator.num_pages,
        "total_count": paginator.count,
        "jobs": job_list
    }, json_dumps_params={'ensure_ascii': False})

def favorite(request):
    return render(request,"jobs/favorite.html")



