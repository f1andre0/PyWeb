
# utils.py
import re

def parse_salary(s):
    """
    解析薪资字符串，如 '15k-25k'，返回平均值（千元）。
    """
    if not isinstance(s, str):
        return None
    s = s.lower().replace('k', '')
    
    try:
        # 匹配 "数字-数字" 的格式
        matches = re.findall(r'(\d+)', s)
        if len(matches) >= 2:
            min_s = int(matches[0])
            max_s = int(matches[1])
            return (min_s + max_s) / 2.0
        # 匹配只有一个数字的格式
        elif len(matches) == 1:
            return int(matches[0])
    except:
        return None
    return None