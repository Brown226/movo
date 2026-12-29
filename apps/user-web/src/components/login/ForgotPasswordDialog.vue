<script setup lang="ts">
import { onBeforeUnmount, ref, watch } from 'vue'
import {
  fetchForgotPasswordQuestions,
  resetPasswordBySecurityAnswers,
  securityErrorText,
  type ForgotQuestionResult,
} from '../../api/securityQuestions'
import {
  emailRecoveryErrorText,
  fetchEmailRecoveryEnabled,
  resetPasswordByEmailCode,
  sendEmailResetCode,
} from '../../api/passwordEmailRecovery'

const props = defineProps<{
  open: boolean
  initialUsername?: string
}>()

const emit = defineEmits<{
  (event: 'close'): void
  (event: 'reset-success', loginName: string): void
}>()

const mode = ref<'email' | 'security'>('security')
const emailAvailable = ref(false)

const emailStep = ref<'account' | 'verify'>('account')
const emailIdentity = ref('')
const maskedEmail = ref('')
const emailCode = ref('')
const countdown = ref(0)
const sendingCode = ref(false)

const secStep = ref<'account' | 'questions'>('account')
const userInfo = ref<ForgotQuestionResult | null>(null)
const answer1 = ref('')
const answer2 = ref('')

const username = ref('')
const newPassword = ref('')
const confirmPassword = ref('')
const showNewPassword = ref(false)
const loading = ref(false)
const error = ref('')
const notice = ref('')
const seq = ref(0)
let countdownTimer: ReturnType<typeof setInterval> | null = null

function stopCountdown() {
  if (countdownTimer !== null) {
    clearInterval(countdownTimer)
    countdownTimer = null
  }
}

function startCountdown(seconds: number) {
  stopCountdown()
  countdown.value = Math.max(1, Math.round(seconds || 60))
  countdownTimer = setInterval(() => {
    if (countdown.value > 0) countdown.value -= 1
    if (countdown.value <= 0) stopCountdown()
  }, 1000)
}

watch(
  () => props.open,
  (open) => {
    stopCountdown()
    seq.value += 1
    loading.value = false
    sendingCode.value = false
    if (!open) return
    mode.value = 'security'
    emailAvailable.value = false
    emailStep.value = 'account'
    emailIdentity.value = ''
    maskedEmail.value = ''
    emailCode.value = ''
    countdown.value = 0
    secStep.value = 'account'
    username.value = String(props.initialUsername || '').trim()
    userInfo.value = null
    answer1.value = ''
    answer2.value = ''
    newPassword.value = ''
    confirmPassword.value = ''
    showNewPassword.value = false
    error.value = ''
    notice.value = ''

    const token = seq.value
    void fetchEmailRecoveryEnabled().then((enabled) => {
      if (token !== seq.value || !props.open) return
      emailAvailable.value = enabled
      mode.value = enabled ? 'email' : 'security'
    })
  },
)

onBeforeUnmount(stopCountdown)

function resetInputsKeepAccount() {
  emailCode.value = ''
  answer1.value = ''
  answer2.value = ''
  newPassword.value = ''
  confirmPassword.value = ''
  userInfo.value = null
  error.value = ''
  notice.value = ''
}

function requestClose() {
  seq.value += 1
  stopCountdown()
  loading.value = false
  sendingCode.value = false
  emit('close')
}

function switchMode(next: 'email' | 'security') {
  if (loading.value || sendingCode.value || mode.value === next) return
  mode.value = next
  emailStep.value = 'account'
  secStep.value = 'account'
  resetInputsKeepAccount()
}

function backEmailAccount() {
  if (loading.value || sendingCode.value) return
  emailStep.value = 'account'
  emailCode.value = ''
  newPassword.value = ''
  confirmPassword.value = ''
  error.value = ''
  notice.value = ''
}

function backSecAccount() {
  if (loading.value) return
  secStep.value = 'account'
  error.value = ''
  answer1.value = ''
  answer2.value = ''
  newPassword.value = ''
  confirmPassword.value = ''
}

async function submitEmailAccount() {
  if (loading.value) return
  const name = username.value.trim()
  if (!name) {
    error.value = '请输入您的登录账号或绑定邮箱'
    return
  }
  error.value = ''
  notice.value = ''
  const token = ++seq.value
  loading.value = true
  try {
    const result = await sendEmailResetCode(name)
    if (token !== seq.value || !props.open) return
    emailIdentity.value = name
    maskedEmail.value = result.maskedEmail
    emailCode.value = ''
    emailStep.value = 'verify'
    notice.value = '验证码已发送，请登录邮箱查收'
    startCountdown(result.resendAfter || 60)
  } catch (cause) {
    if (token !== seq.value || !props.open) return
    error.value = emailRecoveryErrorText(cause)
  } finally {
    if (token === seq.value) loading.value = false
  }
}

async function resendEmailCode() {
  if (loading.value || sendingCode.value || countdown.value > 0) return
  error.value = ''
  notice.value = ''
  const token = ++seq.value
  sendingCode.value = true
  try {
    const result = await sendEmailResetCode(emailIdentity.value || username.value.trim())
    if (token !== seq.value || !props.open) return
    maskedEmail.value = result.maskedEmail
    emailCode.value = ''
    notice.value = '新验证码已发送，此前发送的验证码已失效'
    startCountdown(result.resendAfter || 60)
  } catch (cause) {
    if (token !== seq.value || !props.open) return
    error.value = emailRecoveryErrorText(cause)
  } finally {
    if (token === seq.value) sendingCode.value = false
  }
}

function validateNewPassword(): boolean {
  if (newPassword.value.length < 10 || newPassword.value.length > 128) {
    error.value = '新密码需为 10–128 位字符'
    return false
  }
  if (newPassword.value !== confirmPassword.value) {
    error.value = '两次输入的新密码不一致'
    return false
  }
  return true
}

async function submitEmailReset() {
  if (loading.value || sendingCode.value) return
  error.value = ''
  notice.value = ''
  if (!/^\d{6}$/.test(emailCode.value.trim())) {
    error.value = '请输入 6 位数字验证码'
    return
  }
  if (!validateNewPassword()) return

  const token = ++seq.value
  loading.value = true
  try {
    const result = await resetPasswordByEmailCode({
      identity: emailIdentity.value,
      code: emailCode.value.trim(),
      newPassword: newPassword.value,
    })
    if (token !== seq.value || !props.open) return
    stopCountdown()
    emit('reset-success', result.loginName || username.value.trim())
  } catch (cause) {
    if (token !== seq.value || !props.open) return
    error.value = emailRecoveryErrorText(cause)
  } finally {
    if (token === seq.value) loading.value = false
  }
}

async function submitSecAccount() {
  if (loading.value) return
  const name = username.value.trim()
  if (!name) {
    error.value = '请输入您的登录账号'
    return
  }
  error.value = ''
  const token = ++seq.value
  loading.value = true
  try {
    const info = await fetchForgotPasswordQuestions(name)
    if (token !== seq.value || !props.open) return
    userInfo.value = info
    secStep.value = 'questions'
  } catch (cause) {
    if (token !== seq.value || !props.open) return
    error.value = securityErrorText(cause)
  } finally {
    if (token === seq.value) loading.value = false
  }
}

async function submitSecReset() {
  if (loading.value) return
  const info = userInfo.value
  if (!info) {
    secStep.value = 'account'
    return
  }
  error.value = ''
  if (answer1.value.trim().length < 2 || answer2.value.trim().length < 2) {
    error.value = '请填写两个密保问题的答案'
    return
  }
  if (!validateNewPassword()) return
  const token = ++seq.value
  loading.value = true
  try {
    await resetPasswordBySecurityAnswers({
      loginName: info.loginName,
      mainId: info.mainId,
      answers: [answer1.value.trim(), answer2.value.trim()],
      newPassword: newPassword.value,
    })
    if (token !== seq.value || !props.open) return
    answer1.value = ''
    answer2.value = ''
    emit('reset-success', info.loginName)
  } catch (cause) {
    if (token !== seq.value || !props.open) return
    error.value = securityErrorText(cause)
  } finally {
    if (token === seq.value) loading.value = false
  }
}
</script>

<template>
  <Teleport to="body">
    <div
      v-if="open"
      class="fp-backdrop fixed inset-0 z-[110] flex items-center justify-center bg-black/50 p-4 backdrop-blur-sm"
      @click.self="requestClose"
    >
      <div class="fp-panel w-full max-w-md rounded-2xl bg-white p-7 shadow-2xl">
        <div class="flex items-start justify-between gap-3">
          <div>
            <h2 class="text-2xl font-bold text-gray-900">找回密码</h2>
            <p class="mt-1 text-sm text-gray-500">
              {{ mode === 'email' ? '通过账号绑定的邮箱接收验证码重置密码' : '通过注册时设置的密保问题自助重置密码' }}
            </p>
          </div>
          <button
            type="button"
            aria-label="关闭"
            class="rounded-lg p-1.5 text-gray-400 transition-colors hover:bg-gray-100 hover:text-gray-600"
            @click="requestClose"
          >
            <svg class="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12" /></svg>
          </button>
        </div>

        <!-- 步骤指示 -->
        <div class="mt-5 flex items-center gap-2 text-xs font-medium">
          <template v-if="mode === 'email'">
            <span :class="emailStep === 'account' ? 'bg-[#0066cc] text-white' : 'bg-blue-50 text-[#0066cc]'" class="rounded-full px-3 py-1">1 获取验证码</span>
            <span class="h-px flex-1 bg-gray-200"></span>
            <span :class="emailStep === 'verify' ? 'bg-[#0066cc] text-white' : 'bg-gray-100 text-gray-400'" class="rounded-full px-3 py-1">2 验证并重置</span>
          </template>
          <template v-else>
            <span :class="secStep === 'account' ? 'bg-[#0066cc] text-white' : 'bg-blue-50 text-[#0066cc]'" class="rounded-full px-3 py-1">1 验证账号</span>
            <span class="h-px flex-1 bg-gray-200"></span>
            <span :class="secStep === 'questions' ? 'bg-[#0066cc] text-white' : 'bg-gray-100 text-gray-400'" class="rounded-full px-3 py-1">2 密保验证并重置</span>
          </template>
        </div>

        <!-- 邮箱模式 第一步：输入账号并发码 -->
        <form v-if="mode === 'email' && emailStep === 'account'" class="mt-6 space-y-4" @submit.prevent="submitEmailAccount">
          <div>
            <label for="fp-username" class="mb-1.5 block text-sm font-medium text-gray-700">登录账号或绑定邮箱</label>
            <input
              id="fp-username"
              v-model="username"
              type="text"
              autocomplete="username"
              maxlength="64"
              placeholder="请输入登录账号或绑定邮箱"
              class="fp-input w-full rounded-xl border border-gray-300 px-3.5 py-3 text-sm text-gray-900 outline-none focus:border-transparent focus:ring-2 focus:ring-[#0066cc]"
              @input="error = ''"
            />
          </div>
          <p v-if="error" role="alert" class="rounded-xl bg-red-50 px-3.5 py-2.5 text-sm leading-relaxed text-red-600">{{ error }}</p>
          <div class="rounded-xl bg-blue-50/70 px-3.5 py-3 text-xs leading-relaxed text-slate-600">
            提示：验证码将发送到该账号绑定的邮箱，有效期 10 分钟。若未绑定邮箱，可点击下方“使用密保问题找回”或联系管理员。
          </div>
          <button
            type="submit"
            :disabled="loading || sendingCode"
            class="w-full rounded-xl bg-[#0066cc] px-4 py-3 text-sm font-semibold text-white shadow-md transition-all hover:bg-[#0052a3] disabled:cursor-not-allowed disabled:opacity-60"
          >
            {{ loading ? '正在发送验证码…' : '获取邮箱验证码' }}
          </button>
        </form>

        <!-- 邮箱模式 第二步：验证码 + 新密码 -->
        <form v-else-if="mode === 'email' && emailStep === 'verify'" class="mt-6 space-y-4" @submit.prevent="submitEmailReset">
          <div class="rounded-xl bg-slate-50 px-3.5 py-2.5 text-xs leading-relaxed text-slate-600">
            正在找回账号：<span class="font-semibold text-slate-900">{{ emailIdentity }}</span>
            <div v-if="maskedEmail" class="mt-0.5">
              验证码发送至：<span class="font-semibold text-[#0066cc]">{{ maskedEmail }}</span>
            </div>
          </div>

          <div>
            <label for="fp-email-code" class="mb-1.5 block text-sm font-medium text-gray-700">邮箱验证码（6 位数字）</label>
            <div class="flex gap-2.5">
              <input
                id="fp-email-code"
                v-model="emailCode"
                type="text"
                inputmode="numeric"
                autocomplete="one-time-code"
                maxlength="6"
                placeholder="输入 6 位验证码"
                class="fp-input min-w-0 flex-1 rounded-xl border border-gray-300 px-3.5 py-2.5 text-sm tracking-widest text-gray-900 outline-none focus:border-transparent focus:ring-2 focus:ring-[#0066cc]"
                @input="emailCode = emailCode.replace(/\D/g, ''); error = ''"
              />
              <button
                type="button"
                :disabled="loading || sendingCode || countdown > 0"
                class="shrink-0 rounded-xl border border-[#0066cc]/30 bg-white px-3.5 text-sm font-medium text-[#0066cc] transition-colors hover:bg-blue-50 disabled:cursor-not-allowed disabled:opacity-50"
                @click="resendEmailCode"
              >
                <span v-if="sendingCode">发送中…</span>
                <span v-else-if="countdown > 0">{{ countdown }} 秒后重发</span>
                <span v-else>重新获取</span>
              </button>
            </div>
          </div>

          <div>
            <label for="fp-new-password" class="mb-1.5 block text-sm font-medium text-gray-700">新密码（10–128 位）</label>
            <div class="relative">
              <input
                id="fp-new-password"
                v-model="newPassword"
                :type="showNewPassword ? 'text' : 'password'"
                autocomplete="new-password"
                maxlength="128"
                placeholder="请输入新密码（10–128 位）"
                class="fp-input w-full rounded-xl border border-gray-300 py-2.5 pl-3.5 pr-14 text-sm text-gray-900 outline-none focus:border-transparent focus:ring-2 focus:ring-[#0066cc]"
                @input="error = ''"
              />
              <button
                type="button"
                class="absolute inset-y-0 right-0 px-3 text-xs font-medium text-[#0066cc]"
                @click="showNewPassword = !showNewPassword"
              >{{ showNewPassword ? '隐藏' : '显示' }}</button>
            </div>
          </div>

          <div>
            <label for="fp-confirm-password" class="mb-1.5 block text-sm font-medium text-gray-700">确认新密码</label>
            <input
              id="fp-confirm-password"
              v-model="confirmPassword"
              :type="showNewPassword ? 'text' : 'password'"
              autocomplete="new-password"
              maxlength="128"
              placeholder="请再次输入新密码"
              class="fp-input w-full rounded-xl border border-gray-300 px-3.5 py-2.5 text-sm text-gray-900 outline-none focus:border-transparent focus:ring-2 focus:ring-[#0066cc]"
              @input="error = ''"
            />
          </div>

          <p v-if="error" role="alert" class="rounded-xl bg-red-50 px-3.5 py-2.5 text-sm leading-relaxed text-red-600">{{ error }}</p>
          <p v-else-if="notice" role="status" class="rounded-xl bg-green-50 px-3.5 py-2.5 text-xs text-green-700">{{ notice }}</p>

          <div class="flex gap-3">
            <button
              type="button"
              :disabled="loading || sendingCode"
              class="w-24 shrink-0 rounded-xl border border-gray-200 px-3 py-3 text-sm font-medium text-gray-600 transition-colors hover:bg-gray-50 disabled:opacity-60"
              @click="backEmailAccount"
            >上一步</button>
            <button
              type="submit"
              :disabled="loading || sendingCode"
              class="flex-1 rounded-xl bg-[#0066cc] px-4 py-3 text-sm font-semibold text-white shadow-md transition-all hover:bg-[#0052a3] disabled:cursor-not-allowed disabled:opacity-60"
            >
              {{ loading ? '正在重置…' : '确认重置密码' }}
            </button>
          </div>
        </form>

        <!-- 密保模式 第一步：输入账号 -->
        <form v-else-if="mode === 'security' && secStep === 'account'" class="mt-6 space-y-4" @submit.prevent="submitSecAccount">
          <div>
            <label for="fp-username" class="mb-1.5 block text-sm font-medium text-gray-700">登录账号</label>
            <input
              id="fp-username"
              v-model="username"
              type="text"
              autocomplete="username"
              maxlength="64"
              placeholder="请输入登录账号或绑定邮箱"
              class="fp-input w-full rounded-xl border border-gray-300 px-3.5 py-3 text-sm text-gray-900 outline-none focus:border-transparent focus:ring-2 focus:ring-[#0066cc]"
              @input="error = ''"
            />
          </div>
          <p v-if="error" role="alert" class="rounded-xl bg-red-50 px-3.5 py-2.5 text-sm leading-relaxed text-red-600">{{ error }}</p>
          <div class="rounded-xl bg-blue-50/70 px-3.5 py-3 text-xs leading-relaxed text-slate-600">
            提示：密保问题在注册时设置；若老账号未设置过密保，可先登录后在右上角“个人资料”中设置密保，或联系数字化管理科-田科达重置。
          </div>
          <button
            type="submit"
            :disabled="loading"
            class="w-full rounded-xl bg-[#0066cc] px-4 py-3 text-sm font-semibold text-white shadow-md transition-all hover:bg-[#0052a3] disabled:cursor-not-allowed disabled:opacity-60"
          >
            {{ loading ? '正在查询…' : '下一步：验证密保' }}
          </button>
        </form>

        <!-- 密保模式 第二步：回答密保 + 新密码 -->
        <form v-else class="mt-6 space-y-4" @submit.prevent="submitSecReset">
          <div class="rounded-xl bg-slate-50 px-3.5 py-2.5 text-xs text-slate-600">
            正在找回账号：<span class="font-semibold text-slate-900">{{ userInfo?.loginName }}</span>
            <span v-if="userInfo?.orgName" class="ml-1 text-slate-500">（{{ userInfo?.orgName }}）</span>
          </div>

          <div v-for="(q, idx) in userInfo?.questions || []" :key="idx" class="space-y-1.5">
            <label :for="`fp-answer-${idx}`" class="block text-sm font-medium text-gray-700">密保问题 {{ idx + 1 }}：{{ q }}</label>
            <input
              :id="`fp-answer-${idx}`"
              :value="idx === 0 ? answer1 : answer2"
              type="text"
              autocomplete="off"
              maxlength="64"
              placeholder="请输入密保答案"
              class="fp-input w-full rounded-xl border border-gray-300 px-3.5 py-2.5 text-sm text-gray-900 outline-none focus:border-transparent focus:ring-2 focus:ring-[#0066cc]"
              @input="idx === 0 ? (answer1 = ($event.target as HTMLInputElement).value) : (answer2 = ($event.target as HTMLInputElement).value); error = ''"
            />
          </div>

          <div>
            <label for="fp-new-password" class="mb-1.5 block text-sm font-medium text-gray-700">新密码（至少 10 位）</label>
            <div class="relative">
              <input
                id="fp-new-password"
                v-model="newPassword"
                :type="showNewPassword ? 'text' : 'password'"
                autocomplete="new-password"
                maxlength="128"
                placeholder="请输入新密码（10–128 位）"
                class="fp-input w-full rounded-xl border border-gray-300 py-2.5 pl-3.5 pr-14 text-sm text-gray-900 outline-none focus:border-transparent focus:ring-2 focus:ring-[#0066cc]"
                @input="error = ''"
              />
              <button
                type="button"
                class="absolute inset-y-0 right-0 px-3 text-xs font-medium text-[#0066cc]"
                @click="showNewPassword = !showNewPassword"
              >{{ showNewPassword ? '隐藏' : '显示' }}</button>
            </div>
          </div>

          <div>
            <label for="fp-confirm-password" class="mb-1.5 block text-sm font-medium text-gray-700">确认新密码</label>
            <input
              id="fp-confirm-password"
              v-model="confirmPassword"
              :type="showNewPassword ? 'text' : 'password'"
              autocomplete="new-password"
              maxlength="128"
              placeholder="请再次输入新密码"
              class="fp-input w-full rounded-xl border border-gray-300 px-3.5 py-2.5 text-sm text-gray-900 outline-none focus:border-transparent focus:ring-2 focus:ring-[#0066cc]"
              @input="error = ''"
            />
          </div>

          <p v-if="error" role="alert" class="rounded-xl bg-red-50 px-3.5 py-2.5 text-sm leading-relaxed text-red-600">{{ error }}</p>

          <div class="flex gap-3">
            <button
              type="button"
              :disabled="loading"
              class="w-28 shrink-0 rounded-xl border border-gray-200 px-3 py-3 text-sm font-medium text-gray-600 transition-colors hover:bg-gray-50 disabled:opacity-60"
              @click="backSecAccount"
            >上一步</button>
            <button
              type="submit"
              :disabled="loading"
              class="flex-1 rounded-xl bg-[#0066cc] px-4 py-3 text-sm font-semibold text-white shadow-md transition-all hover:bg-[#0052a3] disabled:cursor-not-allowed disabled:opacity-60"
            >
              {{ loading ? '正在重置…' : '确认重置密码' }}
            </button>
          </div>
        </form>

        <!-- 模式切换入口 -->
        <div v-if="emailAvailable || emailStep === 'account'" class="mt-4 text-center">
          <button
            v-if="mode === 'email'"
            type="button"
            :disabled="loading || sendingCode"
            class="text-xs font-medium text-[#0066cc] hover:underline disabled:opacity-50"
            @click="switchMode('security')"
          >未绑定邮箱？使用密保问题找回</button>
          <button
            v-else-if="emailAvailable"
            type="button"
            :disabled="loading"
            class="text-xs font-medium text-[#0066cc] hover:underline disabled:opacity-50"
            @click="switchMode('email')"
          >使用邮箱验证码找回</button>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
.fp-panel,
html.theme-dark .fp-panel {
  background-color: #ffffff !important;
  color: #111827 !important;
}
.fp-panel h2 {
  color: #111827 !important;
}
.fp-panel label {
  color: #374151 !important;
}
.fp-input,
html.theme-dark .fp-input {
  background-color: #ffffff !important;
  color: #111827 !important;
  border-color: #d1d5db !important;
}
</style>