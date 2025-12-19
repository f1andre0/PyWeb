import requests
import json
import time

# --- 配置 ---
BASE_URL = "http://127.0.0.1:5000"
session = requests.Session()
session.trust_env = False  # 忽略系统代理，防止报错

# --- 模拟前端发送的数据 (用户填写的问卷) ---
TEST_PAYLOAD = {
    "city": "上海",
    "profile": {
        "role": "Java开发工程师",  # 对应 PDF 问题一
        "skills": ["Java", "Spring Family (Spring Boot/Cloud)", "MySQL", "Redis"],  # 对应 PDF 问题二
        "preferences": ["稳定的大公司平台"]  # 对应 PDF 问题三
    }
}


def print_step(title):
    print(f"\n{'=' * 20} {title} {'=' * 20}")


def test_1_recommend():
    """ 测试接口 1: 岗位推荐 """
    print_step("测试接口 1: 岗位推荐 (/api/recommend)")
    url = f"{BASE_URL}/api/recommend"

    try:
        print(f"📤 发送数据: {TEST_PAYLOAD['profile']['role']} @ {TEST_PAYLOAD['city']}")
        resp = session.post(url, json=TEST_PAYLOAD)

        if resp.status_code == 200:
            data = resp.json()
            jobs = data.get('jobs', [])
            print(f"✅ 调用成功! 后端返回消息: {data.get('message')}")
            print(f"📊 推荐结果 (Top 3):")
            for i, job in enumerate(jobs[:3]):
                print(f"   {i + 1}. [{job['company']}] {job['title']} | 薪资:{job['salary']} | {job['city']}")
        else:
            print(f"❌ 调用失败: {resp.status_code} {resp.text}")
    except Exception as e:
        print(f"❌ 连接错误: {e}")


def test_2_predict():
    """ 测试接口 2: 薪资预测 """
    print_step("测试接口 2: 薪资预测 (/api/predict_salary)")
    url = f"{BASE_URL}/api/predict_salary"

    # 这个接口只需要 role 和 city
    payload = {
        "role": TEST_PAYLOAD['profile']['role'],
        "city": TEST_PAYLOAD['city']
    }

    try:
        print(f"📤 发送数据: {payload}")
        resp = session.post(url, json=payload)

        if resp.status_code == 200:
            data = resp.json()
            print(f"✅ 调用成功!")
            print(f"💰 基准薪资: {data.get('base_salary')}k")
            print(f"📈 未来趋势(yAxis): {data['chart_data']['yAxis']}")
            print(f"📝 简短结论: {data.get('analysis')}")
        else:
            print(f"❌ 调用失败: {resp.status_code} {resp.text}")
    except Exception as e:
        print(f"❌ 连接错误: {e}")


def test_3_ai_analysis():
    """ 测试接口 3: AI 总分析 (RAG) """
    print_step("测试接口 3: AI 分析 (/api/ai_analysis)")
    url = f"{BASE_URL}/api/ai_analysis"

    try:
        print(f"📤 发送完整用户画像... (请等待 AI 生成)")
        start_time = time.time()
        resp = session.post(url, json=TEST_PAYLOAD)
        duration = time.time() - start_time

        if resp.status_code == 200:
            data = resp.json()
            print(f"✅ 调用成功! (耗时 {duration:.2f}s)")
            print(f"💡 数据来源: {data.get('source')}")
            print("-" * 30)
            print("📝 AI 报告内容预览:")
            print(data.get('analysis')[:150] + "......(后略)")
            print("-" * 30)
        else:
            print(f"❌ 调用失败: {resp.status_code} {resp.text}")
    except Exception as e:
        print(f"❌ 连接错误: {e}")


if __name__ == "__main__":
    print(f"🚀 开始全链路测试 (目标后端: {BASE_URL})")

    # 依次测试三个接口
    test_1_recommend()
    time.sleep(0.5)
    test_2_predict()
    time.sleep(0.5)
    test_3_ai_analysis()