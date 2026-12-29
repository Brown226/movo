<script setup lang="ts">
import { ref, watch } from 'vue'
import { loginWithPassword, type UserProfile } from '../../api/auth'
import { fetchInvitation, registerWithInvitation } from '../../api/invitations'
import {
  fetchRegistrationDepartments,
  registerSelfService,
  securityErrorText,
  type RegistrationDepartment,
} from '../../api/securityQuestions'
import { createSecurityFormState, validateSecurityForm, type SecurityFormState, type SecurityQuestionPair } from '../../utils/securityQuestions'
import { fetchEmailRecoveryEnabled } from '../../api/passwordEmailRecovery'
import DepartmentSelect from './DepartmentSelect.vue'
import SecurityQuestionsFields from './SecurityQuestionsFields.vue'

const props = defineProps<{
  open: boolean
  initialInviteCode?: string
  registrationMode?: 'self' | 'invite'
}>()

const emit = defineEmits<{
  (event: 'close'): void
  (event: 'login-success', payload: { token: string; username: string; profile?: UserProfile }): void
  (event: 'registered', payload: { loginName: string; message: string }): void
}>()

const mode = ref<'self' | 'invite'>('self')
const name = ref('')
const loginName = ref('')
const email = ref('')
const password = ref('')
const confirmation = ref('')
const inviteCode = ref('')
const orgName = ref('')
const inviteVerified = ref(false)
const departmentId = ref('')
const departments = ref<RegistrationDepartment[]>([])
const departmentsLoading = ref(false)
const departmentsError = ref('')
const secForm = ref<SecurityFormState>(createSecurityFormState())
const emailEnabled = ref(false)
const optionsLoading = ref(false)
const error = ref('')
const notice = ref('')
const submitting = ref(false)
const submitStage = ref<'' | 'registering' | 'logging-in' | 'checking-invite'>('')
const seq = ref(0)

watch(
  () => props.open,
  (open) => {
    seq.value += 1
    if (!open) {
      submitting.value = false
      submitStage.value = ''
      return
    }
    mode.value = props.registrationMode || (props.initialInviteCode ? 'invite' : 'self')
    name.value = ''
    loginName.value = ''
    email.value = ''
    password.value = ''
    confirmation.value = ''
    inviteCode.value = String(props.initialInviteCode || '')
    orgName.value = ''
    inviteVerified.value = false
    departmentId.value = ''
    departments.value = []
    departmentsLoading.value = false
    departmentsError.value = ''
    secForm.value = createSecurityFormState()
    emailEnabled.value = false
    optionsLoading.value = false
    error.value = ''
    notice.value = ''
    submitting.value = false
    submitStage.value = ''
    const token = seq.value
    optionsLoading.value = true
    void fetchEmailRecoveryEnabled(true).then((enabled) => {
      if (token !== seq.value || !props.open) return
      emailEnabled.value = enabled
      optionsLoading.value = false
    }).catch(() => {
      if (token === seq.value) optionsLoading.value = false
    })
    if (mode.value === 'self') void loadDepartments()
  },
)

function requestClose() {
  seq.value += 1
  submitting.value = false
  submitStage.value = ''
  departmentsLoading.value = false
  emit('close')
}

async function loadDepartments() {
  if (departmentsLoading.value) return
  const token = seq.value
  departmentsLoading.value = true
  departmentsError.value = ''
  try {
    const list = await fetchRegistrationDepartments()
    if (token !== seq.value || !props.open) return
    departments.value = list
    if (!list.some((item) => item.id === departmentId.value)) departmentId.value = ''
  } catch (cause) {
    if (token !== seq.value || !props.open) return
    departments.value = []
    departmentsError.value = securityErrorText(cause, '部门列表加载失败，请重试')
  } finally {
    if (token === seq.value) departmentsLoading.value = false
  }
}

function switchMode(next: 'self' | 'invite') {
  if (submitting.value || mode.value === next) return
  mode.value = next
  error.value = ''
  notice.value = ''
  if (next === 'self') {
    departmentId.value = ''
    if (!departments.value.length && !departmentsLoading.value) void loadDepartments()
  }
}

async function inspectInvite() {
  if (submitting.value) return
  const code = inviteCode.value.trim()
  if (!code) {
    error.value = '请先输入邀请码'
    return
  }
  const token = ++seq.value
  submitting.value = true
  submitStage.value = 'checking-invite'
  error.value = ''
  notice.value = ''
  try {
    const detail = await fetchInvitation(code)
    if (token !== seq.value || !props.open) return
    orgName.value = detail.orgName
    inviteVerified.value = true
    notice.value = `邀请码有效，将加入组织：${detail.orgName}`
  } catch (cause) {
    if (token !== seq.value || !props.open) return
    orgName.value = ''
    inviteVerified.value = false
    error.value = securityErrorText(cause, '邀请码不可用')
  } finally {
    if (token === seq.value) {
      submitting.value = false
      submitStage.value = ''
    }
  }
}

watch(inviteCode, () => {
  inviteVerified.value = false
  orgName.value = ''
})

async function submit() {
  if (submitting.value) return
  error.value = ''
  notice.value = ''

  const trimmedName = name.value.trim()
  const trimmedLogin = loginName.value.trim()
  const trimmedEmail = email.value.trim()
  if (!trimmedName || !trimmedLogin) {
    error.value = '请填写姓名和登录账号'
    return
  }
  if (!/^[a-zA-Z0-9_.-]{3,64}$/.test(trimmedLogin)) {
    error.value = '登录账号需为 3–64 位字母、数字或 . _ - 组合'
    return
  }
  if (password.value.length < 10 || password.value.length > 128) {
    error.value = '密码需为 10–128 位字符'
    return
  }
  if (password.value !== confirmation.value) {
    error.value = '两次输入的密码不一致'
    return
  }
  if (emailEnabled.value && !trimmedEmail) {
    error.value = '请填写邮箱（用于接收密码找回验证码）'
    return
  }
  if (trimmedEmail && (trimmedEmail.length > 128 || !/^[^@\s]{1,64}@[^@\s]{1,62}$/.test(trimmedEmail))) {
    error.value = '邮箱格式不正确，请检查后重试'
    return
  }
  if (mode.value === 'invite' && !inviteCode.value.trim()) {
    error.value = '请填写邀请码，或切换到“账号注册”直接开通'
    return
  }
  if (mode.value === 'self' && !departmentId.value) {
    error.value = departmentsError.value || '请选择所属部门'
    return
  }
  let securityQuestions: SecurityQuestionPair[] | undefined
  if (!emailEnabled.value) {
    const secCheck = validateSecurityForm(secForm.value)
    if ('message' in secCheck) {
      error.value = secCheck.message
      return
    }
    securityQuestions = secCheck.payload
  }

  const token = ++seq.value
  submitting.value = true
  submitStage.value = 'registering'

  try {
    if (mode.value === 'invite') {
      await registerWithInvitation(inviteCode.value.trim(), {
        loginName: trimmedLogin,
        name: trimmedName,
        email: trimmedEmail,
        password: password.value,
        securityQuestions,
      })
      if (token !== seq.value || !props.open) return
      emit('registered', { loginName: trimmedLogin, message: '邀请注册成功！请使用新账号登录' })
      return
    }

    await registerSelfService({
      name: trimmedName,
      loginName: trimmedLogin,
      email: trimmedEmail,
      departmentId: departmentId.value,
      password: password.value,
      securityQuestions,
    })
    if (token !== seq.value || !props.open) return

    // 自动用刚注册的账号登录，直接打通用户工作台
    submitStage.value = 'logging-in'
    const loginResult = await loginWithPassword(trimmedLogin, password.value)
    if (token !== seq.value || !props.open) return

    if (loginResult.ok && loginResult.token) {
      emit('login-success', { token: loginResult.token, username: trimmedLogin, profile: loginResult.profile })
    } else {
      emit('registered', {
        loginName: trimmedLogin,
        message: '账号注册成功！请使用新账号登录（若需选择组织请按页面提示选择）',
      })
    }
  } catch (cause) {
    if (token !== seq.value || !props.open) return
    error.value = securityErrorText(cause)
  } finally {
    if (token === seq.value) {
      submitting.value = false
      submitStage.value = ''
    }
  }
}
</script>

<template>
  <Teleport to="body">
    <div
      v-if="open"
      class="sr-backdrop fixed inset-0 z-[110] flex items-center justify-center bg-black/50 p-4 backdrop-blur-sm"
      @click.self="requestClose"
    >
      <div class="sr-panel flex max-h-[92vh] w-full max-w-lg flex-col rounded-2xl bg-white shadow-2xl">
        <div class="flex items-start justify-between gap-4 px-7 pt-7">
          <div>
            <h2 class="text-2xl font-bold text-gray-900">开通账号</h2>
            <p class="mt-1 text-sm text-gray-500">直接开通系统账号，注册后立即可登录使用</p>
          </div>
          <button
            type="button"
            aria-label="关闭"
            :disabled="submitting"
            class="rounded-lg p-1.5 text-gray-400 transition-colors hover:bg-gray-100 hover:text-gray-600 disabled:opacity-50"
            @click="requestClose"
          >
            <svg class="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12" /></svg>
          </button>
        </div>

        <!-- 模式切换 Tab -->
        <div v-if="!registrationMode" class="mt-5 px-7">
          <div class="flex rounded-xl bg-slate-100 p-1 text-sm font-medium">
            <button
              type="button"
              :disabled="submitting"
              class="flex-1 rounded-lg py-2 transition-all"
              :class="mode === 'self' ? 'bg-white text-[#0066cc] shadow-sm' : 'text-slate-500 hover:text-slate-700'"
              @click="switchMode('self')"
            >账号注册</button>
            <button
              type="button"
              :disabled="submitting"
              class="flex-1 rounded-lg py-2 transition-all"
              :class="mode === 'invite' ? 'bg-white text-[#0066cc] shadow-sm' : 'text-slate-500 hover:text-slate-700'"
              @click="switchMode('invite')"
            >邀请码注册</button>
          </div>
        </div>

        <form novalidate class="mt-5 space-y-4 overflow-y-auto px-7 pb-6" @submit.prevent="submit">
          <div v-if="mode === 'invite'" class="rounded-xl border border-blue-100 bg-blue-50/40 p-3.5">
            <label for="sr-code" class="mb-1.5 block text-sm font-medium text-gray-700">邀请码 <span class="text-rose-500">*</span></label>
            <div class="flex gap-2">
              <input
                id="sr-code"
                v-model="inviteCode"
                type="text"
                placeholder="输入管理员提供的邀请码"
                :disabled="submitting"
                class="sr-input min-w-0 flex-1 rounded-xl border border-gray-300 bg-white px-3.5 py-2.5 text-sm text-gray-900 outline-none focus:border-transparent focus:ring-2 focus:ring-[#0066cc]"
              />
              <button
                type="button"
                :disabled="submitting || !inviteCode.trim()"
                class="shrink-0 rounded-xl border border-[#0066cc]/30 bg-white px-3.5 text-sm font-medium text-[#0066cc] hover:bg-blue-50 disabled:opacity-50"
                @click="inspectInvite"
              >{{ submitStage === 'checking-invite' ? '验证中…' : '验证' }}</button>
            </div>
            <p v-if="inviteVerified && orgName" class="mt-2 text-xs text-green-700">所属组织：{{ orgName }}</p>
          </div>

          <div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label for="sr-name" class="mb-1.5 block text-sm font-medium text-gray-700">姓名 <span class="text-rose-500">*</span></label>
              <input
                id="sr-name"
                v-model="name"
                type="text"
                maxlength="64"
                autocomplete="name"
                placeholder="请输入姓名"
                :disabled="submitting"
                class="sr-input w-full rounded-xl border border-gray-300 bg-white px-3.5 py-2.5 text-sm text-gray-900 outline-none focus:border-transparent focus:ring-2 focus:ring-[#0066cc]"
                @input="error = ''"
              />
            </div>
            <div>
              <label for="sr-login" class="mb-1.5 block text-sm font-medium text-gray-700">登录账号 <span class="text-rose-500">*</span></label>
              <input
                id="sr-login"
                v-model="loginName"
                type="text"
                maxlength="64"
                autocomplete="username"
                placeholder="3–64 位字母/数字"
                :disabled="submitting"
                class="sr-input w-full rounded-xl border border-gray-300 bg-white px-3.5 py-2.5 text-sm text-gray-900 outline-none focus:border-transparent focus:ring-2 focus:ring-[#0066cc]"
                @input="error = ''"
              />
            </div>
          </div>

          <DepartmentSelect
            v-if="mode === 'self'"
            v-model="departmentId"
            :departments="departments"
            :disabled="submitting"
            :loading="departmentsLoading"
            :load-error="departmentsError"
            id-prefix="sr"
            @retry="loadDepartments"
          />

          <div>
            <label for="sr-email" class="mb-1.5 block text-sm font-medium text-gray-700">
              邮箱
              <span v-if="emailEnabled" class="text-rose-500">*</span>
              <span v-else class="ml-1 text-xs font-normal text-slate-400">（选填）</span>
            </label>
            <input
              id="sr-email"
              v-model="email"
              type="text"
              inputmode="email"
              maxlength="128"
              autocomplete="email"
              :placeholder="emailEnabled ? '用于找回密码，支持内网邮箱' : '选填，留空不影响注册'"
              :disabled="submitting"
              class="sr-input w-full rounded-xl border border-gray-300 bg-white px-3.5 py-2.5 text-sm text-gray-900 outline-none focus:border-transparent focus:ring-2 focus:ring-[#0066cc]"
              @input="error = ''"
            />
          </div>

          <div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label for="sr-password" class="mb-1.5 block text-sm font-medium text-gray-700">密码（至少 10 位） <span class="text-rose-500">*</span></label>
              <input
                id="sr-password"
                v-model="password"
                type="password"
                maxlength="128"
                autocomplete="new-password"
                placeholder="10–128 位密码"
                :disabled="submitting"
                class="sr-input w-full rounded-xl border border-gray-300 bg-white px-3.5 py-2.5 text-sm text-gray-900 outline-none focus:border-transparent focus:ring-2 focus:ring-[#0066cc]"
                @input="error = ''"
              />
            </div>
            <div>
              <label for="sr-confirm" class="mb-1.5 block text-sm font-medium text-gray-700">确认密码 <span class="text-rose-500">*</span></label>
              <input
                id="sr-confirm"
                v-model="confirmation"
                type="password"
                maxlength="128"
                autocomplete="new-password"
                placeholder="再次输入密码"
                :disabled="submitting"
                class="sr-input w-full rounded-xl border border-gray-300 bg-white px-3.5 py-2.5 text-sm text-gray-900 outline-none focus:border-transparent focus:ring-2 focus:ring-[#0066cc]"
                @input="error = ''"
              />
            </div>
          </div>

          <SecurityQuestionsFields v-if="!emailEnabled" v-model="secForm" :disabled="submitting" id-prefix="sr-sec" />

          <p v-if="error" role="alert" class="rounded-xl bg-red-50 px-3.5 py-2.5 text-sm leading-relaxed text-red-600">{{ error }}</p>
          <p v-if="notice" role="status" class="rounded-xl bg-green-50 px-3.5 py-2.5 text-sm text-green-700">{{ notice }}</p>

          <button
            type="submit"
            :disabled="submitting || optionsLoading"
            class="w-full rounded-xl bg-[#0066cc] px-4 py-3 text-sm font-semibold text-white shadow-lg shadow-[#0066cc]/25 transition-all hover:bg-[#0052a3] disabled:cursor-not-allowed disabled:opacity-60"
          >
            <span v-if="submitStage === 'registering'">正在注册…</span>
            <span v-else-if="submitStage === 'logging-in'">注册成功，正在为您登录…</span>
            <span v-else>{{ mode === 'invite' ? '通过邀请码注册' : '立即注册并登录' }}</span>
          </button>

          <p class="text-center text-xs leading-relaxed text-gray-500">
            如需管理员指定部门或岗位角色开通，请联系：数字化管理科-田科达
          </p>
        </form>
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
.sr-panel,
html.theme-dark .sr-panel {
  background-color: #ffffff !important;
  color: #111827 !important;
}
.sr-panel h2 {
  color: #111827 !important;
}
.sr-panel label {
  color: #374151 !important;
}
.sr-input,
html.theme-dark .sr-input {
  background-color: #ffffff !important;
  color: #111827 !important;
  border-color: #d1d5db !important;
}
</style>
