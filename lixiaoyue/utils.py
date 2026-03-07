import requests
import json
import re

AI_BASE_URL = 'https://bailian.cdut.edu.cn/cre_llm/application/'
AI_AK = '0b047ef6bad4e518691949cf1ebce15d'
AI_APP_ID = 'de1a539a-185e-11f1-8cda-56d091224293'


def getChatID():
    url = AI_BASE_URL + 'open_chat'
    headers = {'ak': AI_AK}
    data = {'application_id': AI_APP_ID, 'is_debug': False}

    response = requests.post(url, json=data, headers=headers)
    return response.json().get('data')


def upload_file_to_ai(file_name, file_bytes):
    url = AI_BASE_URL + 'upload_file'
    headers = {'AK': AI_AK}

    files = {
        'application_id': (None, AI_APP_ID),
        'files': (file_name, file_bytes)
    }

    response = requests.post(url, headers=headers, files=files, timeout=30)
    file_info = response.json()['data'][0]
    return {'id': file_info['id'], 'name': file_info['file_name']}


def chat(chat_id, fileId, fileName):
    url = AI_BASE_URL + 'chat'
    headers = {
        'AK': AI_AK,
        'Content-Type': 'application/json'
    }

    data = {
        "stream": True,
        "chat_id": chat_id,
        "question": "评分",
        "mcp_auto_approve": {"enable": False},
        "start_node_params": [
            {
                "parameterName": "file",
                "parameterValue": "File",
                "isRequired": True,
                "viewName": "file",
                "value": {
                    "name": fileName,
                    "id": fileId,
                    "viewName": "file"
                }
            }
        ]
    }

    response = requests.post(url, headers=headers, json=data, stream=True)
    response.encoding = 'utf-8'

    final_content = ""
    for line in response.iter_lines(decode_unicode=True):
        if line and line.strip().startswith('data: '):
            json_str = line.strip()[6:]
            try:
                data_dict = json.loads(json_str)
                if data_dict.get('is_end'):
                    final_content = data_dict.get('content', '')
            except json.JSONDecodeError:
                continue

    return final_content


def get_evaluation_result(file_name, file_bytes):
    """
    供 Django 调用的主函数
    """
    try:
        chat_id = getChatID()
        if not chat_id:
            return {"error": "无法获取 Chat ID"}

        file_info = upload_file_to_ai(file_name, file_bytes)
        raw_content = chat(chat_id, file_info['id'], file_info['name'])

        if not raw_content:
            return {"error": "大模型返回内容为空"}

        # 正则清理并解析 JSON
        cleaned_content = re.sub(r'^```json\s*', '', raw_content.strip(), flags=re.MULTILINE)
        cleaned_content = re.sub(r'\s*```$', '', cleaned_content)

        result_dict = json.loads(cleaned_content)

        return {
            "success": True,
            "score": result_dict.get('score'),
            "comment": result_dict.get('comment', result_dict.get('remark', '未生成评语'))
        }
    except Exception as e:
        return {"error": f"AI评分过程中发生错误: {str(e)}"}