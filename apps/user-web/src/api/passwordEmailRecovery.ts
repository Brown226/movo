const BASE_URL = '/askai-api/api/auth'
const CAPABILITIES_URL = '/askai-api/api/product/capabilities'

export interface EmailCodeSendResult {
  sent: boolean
  maskedEmail: string
  expiresIn: number
  resendAfter: number
}

export interface EmailCodeResetResult {
  loginName: string
}

const EMAIL_ERROR_MESSAGES: Record<string, string> = {
  recovery_account_not_found: '未找到该登录账号',
  recovery_email_missing: '该账号未绑定邮箱，请用密保找回或联系管理员',
  recovery_ambiguous_account: '该账号关联了多个邮箱，请输入完整绑定邮箱找回',
  email_code_invalid: '验证码错误，请核对后重新输入',
  email_code_expired: '验证码已过期，请重新获取验证码',
  email_code_attempts_exceeded: '验证码错误次数过多已失效，请重新获取验证码',
  email_code_cooldown: '发送太频繁，请 60 秒后再试',
  email_send_limit: '获取验证码次数过多，请 1 小时后再试',
  mail_service_unavailable: '邮件服务暂时不可用，请稍后重试或联系管理员',
  email_recovery_disabled: '邮箱找回暂未开启，请使用密保问题找回',
  password_unchanged: '新密码不能与当前密码相同',
  password_change_conflict: '密码已被其他操作修改，请重新获取验证码后重试',
  password_length_invalid: '新密码长度需为 10–128 位',
  rate_limited: '操作过于频繁，请稍后再试',
  email_required: '请填写邮箱',
  email_invalid: '邮箱格式不正确',
}

let cachedEnabled: { value: boolean; at: number } | null = null

async function postJson<T>(url: string, body: Record<string, unknown>, timeoutMs: number): Promise<T> {
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), timeoutMs)
  try {
    const response = await fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
      signal: controller.signal,
    })
    const payload = await response.json().catch(() => ({} as Record<string, unknown>))
    if (!response.ok) {
      const detail = payload?.detail
      if (typeof detail === 'string' && detail) throw new Error(detail)
      if (typeof payload?.message === 'string' && payload.message) throw new Error(payload.message)
      throw new Error(response.status === 429 ? 'rate_limited' : 'invalid_request')
    }
    if (payload && typeof payload === 'object' && (payload as { code?: number }).code === 1) {
      throw new Error(String((payload as { message?: string }).message || 'invalid_request'))
    }
    const data = (payload as { data?: unknown })?.data
    return (data !== undefined ? data : payload) as T
  } catch (cause) {
    if (cause instanceof DOMException && cause.name === 'AbortError') {
      throw new Error('邮件请求超时，请稍后重试')
    }
    throw cause
  } finally {
    clearTimeout(timer)
  }
}

export function emailRecoveryErrorText(cause: unknown, fallback = '操作失败，请稍后重试'): string {
  const raw = cause instanceof Error ? cause.message : typeof cause === 'string' ? cause : ''
  if (!raw) return fallback
  if (EMAIL_ERROR_MESSAGES[raw]) return EMAIL_ERROR_MESSAGES[raw]
  return raw
}

export async function fetchEmailRecoveryEnabled(forceRefresh = false): Promise<boolean> {
  if (!forceRefresh && cachedEnabled && Date.now() - cachedEnabled.at < 30_000) return cachedEnabled.value
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), 8000)
  try {
    const response = await fetch(CAPABILITIES_URL, { signal: controller.signal })
    if (!response.ok) return false
    const body = await response.json().catch(() => ({}))
    const value = Boolean(body?.emailRecoveryEnabled ?? body?.data?.emailRecoveryEnabled)
    cachedEnabled = { value, at: Date.now() }
    return value
  } catch {
    return false
  } finally {
    clearTimeout(timer)
  }
}

export async function sendEmailResetCode(identity: string): Promise<EmailCodeSendResult> {
  return postJson<EmailCodeSendResult>(`${BASE_URL}/password/forgot/email/send`, { identity }, 25_000)
}

export async function resetPasswordByEmailCode(payload: {
  identity: string
  code: string
  newPassword: string
}): Promise<EmailCodeResetResult> {
  return postJson<EmailCodeResetResult>(`${BASE_URL}/password/forgot/email/reset`, { ...payload }, 15_000)
}