import openai
import logging
from typing import Iterator, List, Optional
from .models import ModelProvider
from .utils import ApiKeyManager

from .exceptions import (
    LLMProviderError,
    LLMConfigurationError,
    LLMNetworkError,
    LLMRateLimitError,
    LLMServiceError
)

# 获取 logger
logger = logging.getLogger(__name__)

class BaseProviderAdapter:
    """
    模型适配器, 用来控制模型厂商和对应模型版本
    """
    # 根据provider.name拿到对应Provider
    def __init__(self, provider_name: str):
        try:
            self.model_provider = ModelProvider.objects.get(name=provider_name)
        except ModelProvider.DoesNotExist:
            raise LLMConfigurationError(f"未知的模型提供商: {provider_name}")

        self.provider_name = provider_name
        self.base_url = self.model_provider.base_url
        self.ApiKey = ApiKeyManager.get_key_for_provider(self.provider_name) # 多个Key情况下选择最优Key
        self.api_key = self.ApiKey.api_key

        # 示例数据结构: ["qwen-turbo", "qwen-plus", "qwen-max"]
        self.allowed_models = set(self.model_provider.supported_models or [])

        if not self.api_key:
            raise LLMConfigurationError(f"未找到 {provider_name} 的有效 API Key")

    def validate_model(self, model_name: str) -> str:
        """校验模型白名单"""
        if model_name not in self.allowed_models:
            logger.warning(f"非法模型调用拦截: provider={self.provider_name}, model={model_name}")
            raise LLMConfigurationError(f"不支持的模型: {model_name}")
        return model_name

    def stream_response(self, messages: List[dict], **kwargs) -> Iterator[str]:
        raise NotImplementedError


class QwenAdapter(BaseProviderAdapter):
    """模型选择调用和流式回复生成"""
    def __init__(self, provider_name: str = "qwen"):
        super().__init__(provider_name)

        # 客户端初始化
        self.client = openai.OpenAI(
            api_key=self.api_key,
            base_url=self.base_url,
            timeout=30.0,
            max_retries=1,  # 建议减少自动重试，由上层控制
        )
        # 默认模型确定
        self.default_model = self.model_provider.default_model or "qwen-flash"

        # 确保默认模型也在白名单内
        if self.default_model not in self.allowed_models:
            self.allowed_models.add(self.default_model)

    # 流式传输回答
    def stream_response(self, messages: List[dict], model: Optional[str] = None, **kwargs) -> Iterator[str]:
        # 模型校验 (白名单机制)
        target_model = model if model else self.default_model
        self.validate_model(target_model)

        # 过滤参数
        temperature = kwargs.get('temperature', 0.7)
        top_p = kwargs.get('top_p', 0.8)

        try:
            stream = self.client.chat.completions.create(
                model=target_model,
                messages=messages,
                stream=True,
                temperature=temperature,
                top_p=top_p,
            )

            # 动态返回生成内容
            for chunk in stream:
                if chunk.choices and len(chunk.choices) > 0:
                    delta = chunk.choices[0].delta
                    if delta.content:
                        yield delta.content

        except openai.APIConnectionError as e:
            # 日志脱敏 & 抛出自定义异常
            logger.error(f"Qwen 连接失败: request_id={e.request_id}")
            raise LLMNetworkError("连接模型服务失败") from e

        except openai.RateLimitError as e:
            logger.error(f"Qwen 限流触发: type={e.type}, code={e.code}")
            raise LLMRateLimitError("服务正忙 (Rate Limit)") from e

        except openai.APIStatusError as e:
            # 只记录状态码和 request_id，不记录 response body
            logger.error(f"Qwen 服务端异常: status={e.status_code}, request_id={e.request_id}")
            raise LLMServiceError(f"模型服务异常 ({e.status_code})") from e

        except openai.APIError as e:
            # 捕获其他 OpenAI 库抛出的通用错误
            logger.error(f"Qwen 通用 API 错误: code={e.code}")
            raise LLMProviderError("调用过程发生未知错误") from e

        except Exception as e:
            # 捕获 Python 运行时错误
            logger.exception("Qwen Adapter 发生未预期错误")  # exception 会记录堆栈，但不包含 payload
            raise LLMProviderError("系统内部错误") from e