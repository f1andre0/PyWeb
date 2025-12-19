class LLMProviderError(Exception):
    """LLM 提供商基础异常"""
    pass

class LLMConfigurationError(LLMProviderError):
    """配置错误（如 Model 不在白名单、Key 缺失）"""
    pass

class LLMNetworkError(LLMProviderError):
    """网络连接相关错误（超时、连接中断）"""
    pass

class LLMRateLimitError(LLMProviderError):
    """触发限流"""
    pass

class LLMServiceError(LLMProviderError):
    """上游服务内部错误 (500 等)"""
    pass