export const paRuntimeMessages = {
  'pa.reasoning.title': { zh: '思考过程', en: 'Thinking' },
  'pa.runtime.model_callback_unreachable': {
    zh: '模型回调通道连接失败，请检查后端回调地址配置（DSH_MODEL_GATEWAY_URL）与运行时网络。',
    en: 'Model callback channel is unreachable. Check DSH_MODEL_GATEWAY_URL and runtime networking.',
  },
  'pa.runtime.model_provider_unreachable': {
    zh: '模型服务连接失败，请检查模型服务地址与网络后重试。',
    en: 'Model provider is unreachable. Check the model endpoint and network, then retry.',
  },
  'pa.runtime.insufficient_quota': {
    zh: '模型服务配额不足，请联系管理员调整配额或稍后重试。',
    en: 'Model provider quota exhausted. Contact your administrator or retry later.',
  },
} as const
