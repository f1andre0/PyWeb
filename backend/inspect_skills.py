# inspect_skills.py
import pandas as pd
import ast
from collections import Counter

CSV_PATH = 'clean_jobs.csv'
TOP_N = 200

print(f"正在读取 '{CSV_PATH}'...")
try:
    df = pd.read_csv(CSV_PATH)
except FileNotFoundError:
    print(f"错误: 找不到文件 '{CSV_PATH}'")
    exit()

print("文件读取成功，开始解析技能...")

skill_sets = df['skills'].fillna('[]').map(
    lambda x: ast.literal_eval(x) if isinstance(x, str) else x
)

# 统计所有技能的出现频率
all_skills_flat = [skill for skills_list in skill_sets for skill in skills_list]
skill_counts = Counter(all_skills_flat)

print(f"\n--- 数据集中最常见的 Top {TOP_N} 个技能 ---")
# 打印一个列表，方便复制粘贴
print("\n可以直接复制到代码中的技能名列表:")
top_skill_names = [skill for skill, count in skill_counts.most_common(TOP_N)]
print(top_skill_names)

print("\n\n详细列表 (技能名 --> 出现次数):")
for i, (skill, count) in enumerate(skill_counts.most_common(TOP_N)):
    print(f"{i+1:2d}. '{skill}' --> {count} 次")

print("\n--- 操作建议 ---")
print("请参考上面的技能列表，用你数据中【真实存在】的技能名，去更新 app.py 中的 `role_skill_map` 字典和你的测试命令。")