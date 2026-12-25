import assert from 'node:assert/strict'
import {
  fetchForgotPasswordQuestions,
  fetchRegistrationDepartments,
  registerSelfService,
  resetPasswordBySecurityAnswers,
  securityErrorText,
  type SecurityQuestionPair,
} from '../src/api/securityQuestions'

const PAIRS: SecurityQuestionPair[] = [
  { question: '您的小学名称是？', answer: '实验第一小学' },
  { question: '您的出生地是？', answer: '石家庄' },
]

assert.equal(
  securityErrorText('self_registration_disabled'),
  '当前未开放自助注册，请联系管理员开通账号',
)
assert.equal(
  securityErrorText('invite_registration_disabled'),
  '当前开放自助注册，暂不支持邀请码注册',
)
assert.equal(securityErrorText('rate_limited'), '操作过于频繁，请稍后再试')
assert.equal(
  securityErrorText('invalid_recovery_credentials'),
  '账号或密保答案不正确，请核对后重新输入',
)
assert.equal(securityErrorText('unknown_code'), 'unknown_code')
assert.equal(securityErrorText('', '兜底文案'), '兜底文案')

const originalFetch = globalThis.fetch
let calls: Array<{ url: string; init?: RequestInit }> = []
let nextResponse: (url: string) => { status: number; body: unknown } = () => ({ status: 200, body: {} })

globalThis.fetch = (async (input: string | URL | Request, init?: RequestInit) => {
  const url = String(input)
  calls.push({ url, init })
  const { status, body } = nextResponse(url)
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })
}) as typeof fetch

async function run() {
  calls = []
  nextResponse = () => ({
    status: 200,
    body: { code: 0, data: { departments: [{ id: 'd1', name: '河北分公司', depth: 0, branch: '河北分公司', path: ['河北分公司'] }] } },
  })
  const departments = await fetchRegistrationDepartments()
  assert.equal(calls[0].url, '/askai-api/api/auth/register/departments')
  assert.equal(departments.length, 1)
  assert.equal(departments[0].name, '河北分公司')

  calls = []
  nextResponse = () => ({ status: 403, body: { detail: 'self_registration_disabled' } })
  await assert.rejects(
    () => fetchRegistrationDepartments(),
    (error: unknown) => error instanceof Error && error.message === 'self_registration_disabled',
  )

  calls = []
  nextResponse = () => ({ status: 200, body: { code: 0, data: { loginName: 'zhangsan', mainId: 'tenant-1' } } })
  const registered = await registerSelfService({
    name: '张三',
    loginName: 'zhangsan',
    departmentId: 'd1',
    password: 'StrongPass123',
    securityQuestions: PAIRS,
  })
  assert.equal(calls[0].url, '/askai-api/api/auth/register')
  assert.equal(calls[0].init?.method, 'POST')
  assert.deepEqual(registered, { loginName: 'zhangsan', mainId: 'tenant-1' })

  calls = []
  nextResponse = () => ({ status: 200, body: { code: 0, data: { questions: ['问题一', '问题二'] } } })
  const questions = await fetchForgotPasswordQuestions('zhangsan')
  assert.equal(calls[0].url, '/askai-api/api/auth/password/forgot/questions')
  assert.deepEqual(questions.questions, ['问题一', '问题二'])

  calls = []
  nextResponse = () => ({ status: 400, body: { detail: 'invalid_recovery_credentials' } })
  await assert.rejects(
    () => resetPasswordBySecurityAnswers({ loginName: 'zhangsan', answers: ['a', 'b'], newPassword: 'StrongPass123' }),
    (error: unknown) => error instanceof Error && error.message === 'invalid_recovery_credentials',
  )
  assert.equal(calls[0].url, '/askai-api/api/auth/password/forgot/reset')
  assert.equal(calls[0].init?.method, 'POST')

  globalThis.fetch = originalFetch
  console.log('registration and recovery api tests passed')
}

await run()
