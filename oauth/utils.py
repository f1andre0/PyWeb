import secrets
import hashlib
import base64
import json,logging

logger = logging.getLogger(__name__)

def generate_code_verifier(length=128):
    """生成符合 RFC 7636 的 code_verifier"""
    return secrets.token_urlsafe(length // 2)

def generate_code_challenge(code_verifier):
    """根据 code_verifier 生成 S256 code_challenge"""
    sha256 = hashlib.sha256(code_verifier.encode('utf-8')).digest()
    return base64.urlsafe_b64encode(sha256).rstrip(b'=').decode('utf-8')

def encode_state(data: dict) -> str:
    """将字典编码为安全的 state 字符串（Base64 URL 安全）"""
    json_str = json.dumps(data, separators=(',', ':'))
    return base64.urlsafe_b64encode(json_str.encode()).decode().rstrip('=')

def decode_state(state: str) -> dict:
    """解码 state 字符串为字典"""
    if not state:
        return {}
    try:
        padded = state + '=' * (-len(state) % 4)
        json_str = base64.urlsafe_b64decode(padded).decode()
        return json.loads(json_str)
    except Exception as e:
        logger.warning(f"decode_state failed: {e}")
        return {}