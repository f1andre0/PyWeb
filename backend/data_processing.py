import pandas as pd
import ast
from utils import parse_salary

# --- 1. 修改文件名配置 ---
RAW_CSV_PATH = '3.csv'  # 指向你的新文件
CLEAN_CSV_PATH = 'clean_jobs_3.csv'  # 输出的新清洗文件


def main():
    print(f"开始读取原始数据: {RAW_CSV_PATH}")
    try:
        # 读取 CSV (不指定 dtype，防止因 ID 列全空导致的类型错误)
        df = pd.read_csv(RAW_CSV_PATH)
    except FileNotFoundError:
        print(f"错误: 找不到原始数据文件 '{RAW_CSV_PATH}'。")
        return

    # =======================================================
    # 【新增】处理中文列名映射 (防止爬虫下来的列名是中文)
    # =======================================================
    col_mapping = {
        '公司规模': 'companySize',
        '融资阶段': 'companyStage',
        '公司简称': 'companyShortName',
        '公司名称': 'companyShortName',
        '职位名称': 'positionName',
        '城市': 'city',
        '薪资': 'salary',
        '学历要求': 'education',
        '工作经验': 'workExperience',
        '技能标签': 'positionLabel'
    }
    df.rename(columns=col_mapping, inplace=True)

    print("检测到需重新生成 ID，正在生成 job_0, job_1 ...")
    df['positionId'] = ['job_' + str(i) for i in range(len(df))]
    # =======================================================

    cols_to_keep = [
        'positionId', 'positionName', 'salary', 'salaryMonth', 'city',
        'district', 'workExperience', 'education', 'positionLabel',
        'companyShortName', 'companySize', 'companyStage'
    ]

    existing_cols = [c for c in cols_to_keep if c in df.columns]
    df = df[existing_cols].copy()

    def parse_labels(x):
        try:
            return ast.literal_eval(x)
        except (ValueError, SyntaxError):
            return []

    if 'positionLabel' in df.columns:
        df['positionLabel'] = df['positionLabel'].astype(str)
        df['skills'] = df['positionLabel'].apply(parse_labels)
    else:
        df['skills'] = [[] for _ in range(len(df))]

    # 2. 解析薪资
    if 'salary' in df.columns:
        df['salary_k'] = df['salary'].apply(parse_salary)

        def normalize_salary(row):
            s_k = row['salary_k']
            s_m = row.get('salaryMonth', 0)
            if pd.isna(s_k): return None
            # 处理 salaryMonth 可能的空值或非数字
            try:
                s_m = float(s_m)
            except:
                s_m = 0

            if s_m > 12: return s_k * s_m / 12.0
            return s_k

        df['salary_k_per_month'] = df.apply(normalize_salary, axis=1)
    else:
        df['salary_k_per_month'] = 0

    # 3. 清洗城市名
    if 'city' in df.columns:
        df['city'] = df['city'].apply(lambda x: str(x).strip() if pd.notna(x) else '')
    else:
        df['city'] = ''

    # 4. 筛选掉关键信息缺失的行
    # 现在 positionId 肯定是有的，主要看薪资和城市
    df.dropna(subset=['positionId', 'city', 'salary_k_per_month'], inplace=True)
    df = df[df['city'] != '']  # 确保城市名不为空
    df = df[df['skills'].apply(len) > 0]  # 确保有技能

    # 5. 去重 (以防万一)
    df.drop_duplicates(subset=['positionId'], keep='first', inplace=True)

    # 6. 整理并保存最终文件
    final_cols = {
        'positionId': 'positionId',
        'positionName': 'positionName',
        'salary_k_per_month': 'salary',  # 这里我们要把计算好的数字列重命名为 'salary'
        'city': 'city',
        'workExperience': 'experience',
        'education': 'education',
        'companyShortName': 'company',
        'skills': 'skills',
        'companySize': 'companySize',
        'companyStage': 'companyStage'
    }

    cols_to_use = [col for col in final_cols.keys() if col in df.columns]
    df_clean = df[cols_to_use].copy()

    df_clean.rename(columns=final_cols, inplace=True)

    df_clean.to_csv(CLEAN_CSV_PATH, index=False)
    print(f"数据清洗完成！共处理了 {len(df_clean)} 条数据。")
    print(f"已保存至: {CLEAN_CSV_PATH}")


if __name__ == '__main__':
    main()