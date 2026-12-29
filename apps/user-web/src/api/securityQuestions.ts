export interface SecurityQuestionPair {
  question: string
  answer: string
}

export interface ForgotQuestionResult {
  loginName: string
  mainId: string
  name: string
  orgName: string
  questions: string[]
}

export interface MySecurityQuestionsResult {
  configured: boolean
  questions: string[]
}

export interface RegistrationDepartment {
  id: string
  name: string
  depth: number
  branch: string
  path: string[]
}

const BASE_URL = '/askai-api/api/auth'

const ERROR_MESSAGES: Record<string, string> = {
  account_not_found: '账号或密保信息不正确，请核对后重试',
  invalid_recovery_credentials: '账号或密保答案不正确，请核对后重新输入',
  self_registration_disabled: '当前未开放自助注册，请联系管理员开通账号',
  invite_registration_disabled: '当前开放自助注册，暂不支持邀请码注册',
  rate_limited: '操作过于频繁，请稍后再试',
  security_questions_not_set: '该账号尚未设置密保问题。请联系管理员重置密码（老账号登录后可在“个人资料”中设置密保）',
  security_answer_incorrect: '账号或密保答案不正确，请核对后重新输入（连续错误 5 次将锁定 10 分钟）',
  security_recovery_locked: '密保错误次数过多，已临时锁定，请 10 分钟后再试',
  password_change_conflict: '密码已被其他操作修改，请重新验证密保后再试',
  current_password_incorrect: '当前密码不正确，请重新输入',
  login_name_taken: '该登录账号已被使用，请换一个登录名',
  login_name_reserved: '该登录名属于管理员保留账号，请更换其他登录名',
  login_name_invalid: '登录名需为 3–64 位字母、数字或 . _ - 组合',
  password_length_invalid: '密码长度需为 10–128 位字符',
  email_required: '请填写邮箱（用于接收密码找回验证码）',
  email_invalid: '邮箱格式不正确，请检查后重试',
  email_taken: '该邮箱已被其他成员使用，请更换邮箱',
  name_required: '请填写姓名',
  security_questions_count: '请设置 2 个密保问题',
  security_question_invalid: '密保问题需为 2–64 个字符',
  security_answer_invalid: '密保答案需为 2–64 个字符',
  security_question_duplicate: '两个密保问题不能相同',
  department_invalid: '所选部门不存在或已停用，请重新选择',
  tenant_unavailable: '系统尚未完成组织初始化，请联系管理员处理',
  department_unavailable: '未找到可用的默认部门，请联系管理员处理',
  role_unavailable: '默认岗位角色配置异常，请联系管理员处理',
  role_assignment_failed: '默认岗位角色分配失败，请联系管理员处理',
  setup_incomplete: '系统尚未完成初始化，请先在管理后台完成 Setup',
  invalid_request: '输入内容不符合要求（密码需 10–128 位，密保问题 2–64 字、答案 2–64 字）',
  unauthorized: '登录状态已失效，请重新登录后再设置',
}

async function readApiResponse(response: Response): Promise<any> {
  const body = await response.json().catch(() => ({} as Record<string, unknown>))
  if (!response.ok) {
    const detail = body?.detail
    if (typeof detail === 'string' && detail) {
      throw new Error(detail)
    }
    if (typeof body?.message === 'string' && body.message) {
      throw new Error(body.message)
    }
    throw new Error(response.status === 401 ? 'unauthorized' : 'invalid_request')
  }
  if (body && typeof body === 'object' && body.code === 1) {
    throw new Error(typeof body.message === 'string' ? body.message : 'invalid_request')
  }
  return body?.data !== undefined ? body.data : body
}

export function securityErrorText(cause: unknown, fallback = '操作失败，请稍后重试'): string {
  const raw = cause instanceof Error ? cause.message : typeof cause === 'string' ? cause : ''
  if (!raw) return fallback
  if (ERROR_MESSAGES[raw]) return ERROR_MESSAGES[raw]
  return raw
}

export async function fetchRegistrationDepartments(): Promise<RegistrationDepartment[]> {
  const response = await fetch(`${BASE_URL}/register/departments`)
  const data = await readApiResponse(response)
  const rows = Array.isArray(data?.departments) ? data.departments : []
  return rows.filter((row: any) => row && typeof row.id === 'string' && typeof row.name === 'string')
}

export async function registerSelfService(payload: {
  name: string
  loginName: string
  email: string
  mobile?: string
  departmentId: string
  password: string
  securityQuestions?: SecurityQuestionPair[]
}): Promise<{ loginName: string; mainId: string }> {
  const response = await fetch(`${BASE_URL}/register`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      name: payload.name,
      loginName: payload.loginName,
      email: payload.email,
      mobile: payload.mobile || '',
      departmentId: payload.departmentId,
      password: payload.password,
      securityQuestions: payload.securityQuestions,
    }),
  })
  return readApiResponse(response)
}

export async function fetchForgotPasswordQuestions(username: string): Promise<ForgotQuestionResult> {
  const response = await fetch(`${BASE_URL}/password/forgot/questions`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username }),
  })
  return readApiResponse(response)
}

export async function resetPasswordBySecurityAnswers(payload: {
  loginName: string
  mainId: string
  answers: string[]
  newPassword: string
}): Promise<{ loginName: string }> {
  const response = await fetch(`${BASE_URL}/password/forgot/reset`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
  return readApiResponse(response)
}

export async function fetchMySecurityQuestions(token: string): Promise<MySecurityQuestionsResult> {
  const response = await fetch(`${BASE_URL}/security-questions`, {
    headers: { Authorization: `Bearer ${token}` },
  })
  return readApiResponse(response)
}

export async function updateMySecurityQuestions(
  token: string,
  currentPassword: string,
  securityQuestions: SecurityQuestionPair[],
): Promise<void> {
  const response = await fetch(`${BASE_URL}/security-questions`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
    body: JSON.stringify({ currentPassword, securityQuestions }),
  })
  await readApiResponse(response)
}
