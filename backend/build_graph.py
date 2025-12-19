# build_graph.py
import pandas as pd
import torch
from torch_geometric.data import HeteroData
import ast
# --- 配置 ---
CLEAN_CSV_PATH = 'clean_jobs_3.csv'
GRAPH_DATA_PATH = 'hetero_data_3.pt'

def main():
    print(f"开始读取清洗后的数据: {CLEAN_CSV_PATH}")
    try:
        df = pd.read_csv(CLEAN_CSV_PATH)
        # 再次确保 skills 列是列表类型
        df['skills'] = df['skills'].apply(lambda x: ast.literal_eval(x) if isinstance(x, str) else x)
    except FileNotFoundError:
        print(f"错误: 找不到清洗后的数据文件 '{CLEAN_CSV_PATH}'。请先运行 data_processing.py。")
        return

    # 1. 建立节点到索引的映射
    # 岗位节点
    job_ids = df['positionId'].unique().tolist()
    job_map = {job_id: i for i, job_id in enumerate(job_ids)}

    # 城市节点
    cities = df['city'].unique().tolist()
    city_map = {city: i for i, city in enumerate(cities)}

    # 技能节点
    all_skills = sorted(list(set(skill for sublist in df['skills'] for skill in sublist)))
    skill_map = {skill: i for i, skill in enumerate(all_skills)}
    
    print(f"图谱信息: {len(job_map)}个岗位, {len(city_map)}个城市, {len(skill_map)}个技能。")

    # 2. 创建异构图对象
    data = HeteroData()

    # 3. 添加节点特征 (这里我们用简单的索引作为初始特征)
    data['job'].x = torch.arange(len(job_map)).view(-1, 1).float()
    data['city'].x = torch.arange(len(city_map)).view(-1, 1).float()
    data['skill'].x = torch.arange(len(skill_map)).view(-1, 1).float()
    
    # 添加薪资作为岗位的标签 (用于训练)
    salary_map = pd.Series(df['salary'].values, index=df['positionId']).to_dict()
    job_salaries = torch.tensor([salary_map.get(job_id, 0) for job_id in job_ids], dtype=torch.float).view(-1, 1)
    data['job'].y = job_salaries

    # 4. 添加边
    # (岗位) -> 'in_city' -> (城市)
    job_indices = [job_map[pid] for pid in df['positionId']]
    city_indices = [city_map[city] for city in df['city']]
    data['job', 'in_city', 'city'].edge_index = torch.tensor([job_indices, city_indices], dtype=torch.long)

    # (岗位) -> 'requires' -> (技能)
    job_skill_src = []
    job_skill_dst = []
    for _, row in df.iterrows():
        job_idx = job_map[row['positionId']]
        for skill in row['skills']:
            if skill in skill_map:
                skill_idx = skill_map[skill]
                job_skill_src.append(job_idx)
                job_skill_dst.append(skill_idx)
    data['job', 'requires', 'skill'].edge_index = torch.tensor([job_skill_src, job_skill_dst], dtype=torch.long)
    
    # 5. 添加反向边 (让信息可以在图中双向流动)
    data['city', 'has_job', 'job'].edge_index = data['job', 'in_city', 'city'].edge_index.flip([0])
    data['skill', 'is_for', 'job'].edge_index = data['job', 'requires', 'skill'].edge_index.flip([0])
    
    # 6. 保存图数据
    torch.save(data, GRAPH_DATA_PATH)
    print(f"图谱构建完成！已保存至: {GRAPH_DATA_PATH}")

if __name__ == '__main__':
    main()