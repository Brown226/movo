<script setup lang="ts">
import { ref, watch } from 'vue'
import {
  fetchForgotPasswordQuestions,
  resetPasswordBySecurityAnswers,
  securityErrorText,
  type ForgotQuestionResult,
} from '../../api/securityQuestions'

const props = defineProps<{
  open: boolean
  initialUsername?: string
}>()

const emit = defineEmits<{
  (event: 'close'): void
  (event: 'reset-success', loginName: string): void
}>()

const step = ref<'account' | 'questions'>('account')
const username = ref('')
const userInfo = ref<ForgotQuestionResult | null>(null)
const answer1 = ref('')
const answer2 = ref('')
const newPassword = ref('')
const confirmPassword = ref('')
const showNewPassword = ref(false)
const loading = ref(false)
const error = ref('')
const seq = ref(0)

watch(
  () => props.open,
  (open) => {
    if (!open) {
      seq.value += 1
      loading.value = false
      return
    }
    step.value = 'account'
    username.value = String(props.initialUsername || '').trim()
    userInfo.value = null
    answer1.value = ''
    answer2.value = ''
    newPassword.value = ''
    confirmPassword.value = ''
    showNewPassword.value = false
    loading.value = false
    error.value = ''
  },
)

function requestClose() {
  seq.value += 1
  loading.value = false
  emit('close')
}

function backToAccount() {
  if (loading.value) return
  step.value = 'account'
  error.value = ''
  answer1.value = ''
  answer2.value = ''
  newPassword.value = ''
  confirmPassword.value = ''
}

async function submitAccount() {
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
    step.value = 'questions'
  } catch (cause) {
    if (token !== seq.value || !props.open) return
    error.value = securityErrorText(cause)
  } finally {
    if (token === seq.value) loading.value = false
  }
}

async function submitReset() {
  if (loading.value) return
  const info = userInfo.value
  if (!info) {
    step.value = 'account'
    return
  }
  error.value = ''
  if (answer1.value.trim().length < 2 || answer2.value.trim().length < 2) {
    error.value = '请填写两个密保问题的答案'
    return
  }
  if (newPassword.value.length < 10 || newPassword.value.length > 128) {
    error.value = '新密码需为 10–128 位字符'
    return
  }
  if (newPassword.value !== confirmPassword.value) {
    error.value = '两次输入的新密码不一致'
    return
  }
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
            <p class="mt-1 text-sm text-gray-500">通过注册时设置的密保问题自助重置密码</p>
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
          <span :class="step === 'account' ? 'bg-[#0066cc] text-white' : 'bg-blue-50 text-[#0066cc]'" class="rounded-full px-3 py-1">1 验证账号</span>
          <span class="h-px flex-1 bg-gray-200"></span>
          <span :class="step === 'questions' ? 'bg-[#0066cc] text-white' : 'bg-gray-100 text-gray-400'" class="rounded-full px-3 py-1">2 密保验证并重置</span>
        </div>

        <!-- 第一步：输入账号 -->
        <form v-if="step === 'account'" class="mt-6 space-y-4" @submit.prevent="submitAccount">
          <div>
            <label for="fp-username" class="mb-1.5 block text-sm font-medium text-gray-700">登录账号</label>
            <input
              id="fp-username"
              v-model="username"
              type="text"
              autocomplete="username"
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

        <!-- 第二步：回答密保 + 新密码 -->
        <form v-else class="mt-6 space-y-4" @submit.prevent="submitReset">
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
              @click="backToAccount"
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
