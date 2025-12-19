# check_compatibility.py
import pandas as pd

def check():
    # --- 这是我们系统中 data_processing.py 脚本所必需的列名 ---
    required_columns = [
        'positionId', 'positionName', 'salary', 'salaryMonth', 'city',
        'district', 'workExperience', 'education', 'positionLabel',
        'companyShortName', 'companySize'
    ]

    # --- 这里填写你想检查的文件名 ---
    file_to_check = '3.csv'

    print(f"--- 开始检查文件 '{file_to_check}' 的兼容性 ---")

    try:
        df_new = pd.read_csv(file_to_check)
        new_columns = df_new.columns.tolist()

        print(f"\n文件 '{file_to_check}' 包含的列:")
        print(new_columns)
        
        print("\n我们系统所必需的列:")
        print(required_columns)

        missing_columns = [col for col in required_columns if col not in new_columns]

        print("\n--- 兼容性分析结果 ---")
        if not missing_columns:
            print(f"✅ 非常棒！文件 '{file_to_check}' 包含了所有必需的列。")
            print("结论: 和我们的系统完全兼容。")
        else:
            print(f"❌ 注意！文件 '{file_to_check}' 缺少以下 {len(missing_columns)} 个必需的列:")
            print(missing_columns)
            print("结论: 无法直接兼容。")

    except FileNotFoundError:
        print(f"\n错误: 找不到文件 '{file_to_check}'。请确保它和本脚本在同一个文件夹下。")
    except Exception as e:
        print(f"\n读取文件时发生未知错误: {e}")

if __name__ == '__main__':
    check()