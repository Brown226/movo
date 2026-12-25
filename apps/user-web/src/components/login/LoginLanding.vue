<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { loginWithPassword, selectTenantAndLogin, type TenantCandidate, type UserProfile } from '../../api/auth'
import { getProductCapabilities } from '../../api/product'
import { t } from '../../composables/i18n'
import ForgotPasswordDialog from './ForgotPasswordDialog.vue'
import SelfRegistrationDialog from './SelfRegistrationDialog.vue'

const props = defineProps<{
  suggestedUsername?: string
}>()

const emit = defineEmits<{
  (event: 'login-success', payload: { token: string; username: string; profile?: UserProfile }): void
  (event: 'open-registration'): void
}>()

const REMEMBER_KEY = 'huashu.remembered-login'

const username = ref(props.suggestedUsername || '')
const password = ref('')
const showpassword = ref(false)
const rememberMe = ref(false)
const errorMessage = ref('')
const isSubmitting = ref(false)
const showForgotModal = ref(false)
const showRegisterModal = ref(false)
const initialInviteCode = typeof window === 'undefined'
  ? ''
  : new URLSearchParams(window.location.search).get('invite_code') || ''
const registrationMode = ref<'self' | 'invite' | undefined>(undefined)
const successMessage = ref('')
let successTimer: ReturnType<typeof setTimeout> | null = null
const challengeToken = ref('')
const tenantCandidates = ref<TenantCandidate[]>([])
const selectedMainId = ref('')
let toastTimer: ReturnType<typeof setTimeout> | null = null

const pendingSelection = computed(() => Boolean(challengeToken.value) && tenantCandidates.value.length > 0)

onMounted(() => {
  try {
    const saved = localStorage.getItem(REMEMBER_KEY)
    if (saved) {
      const parsed = JSON.parse(saved)
      if (parsed?.username) {
        username.value = String(parsed.username)
        password.value = String(parsed.password || '')
        rememberMe.value = true
      }
    }
  } catch {
    // ignore malformed local cache
  }
  void getProductCapabilities()
    .then(payload => {
      if (payload.registrationMode === 'self' || payload.registrationMode === 'invite') {
        registrationMode.value = payload.registrationMode
      }
    })
    .catch(() => {})
})

function showError(message: string) {
  errorMessage.value = message
  if (toastTimer) clearTimeout(toastTimer)
  toastTimer = setTimeout(() => {
    if (errorMessage.value === message) errorMessage.value = ''
  }, 3500)
}

function showSuccess(message: string) {
  successMessage.value = message
  if (successTimer) clearTimeout(successTimer)
  successTimer = setTimeout(() => {
    if (successMessage.value === message) successMessage.value = ''
  }, 5000)
}

function handleResetSuccess(loginName: string) {
  showForgotModal.value = false
  username.value = loginName
  password.value = ''
  rememberMe.value = false
  challengeToken.value = ''
  errorMessage.value = ''
  try { localStorage.removeItem(REMEMBER_KEY) } catch { /* ignore */ }
  showSuccess('密码重置成功，请使用新密码登录')
}

function handleRegisterLoginSuccess(payload: { token: string; username: string; profile?: UserProfile }) {
  showRegisterModal.value = false
  password.value = ''
  emit('login-success', payload)
}

function handleRegistered(payload: { loginName: string; message: string }) {
  showRegisterModal.value = false
  username.value = payload.loginName
  password.value = ''
  challengeToken.value = ''
  errorMessage.value = ''
  showSuccess(payload.message)
}

function persistRemembered() {
  try {
    if (rememberMe.value && username.value.trim()) {
      localStorage.setItem(REMEMBER_KEY, JSON.stringify({ username: username.value.trim(), password: password.value }))
    } else {
      localStorage.removeItem(REMEMBER_KEY)
    }
  } catch {
    // ignore storage failures
  }
}

async function submit() {
  errorMessage.value = ''
  const name = username.value.trim()
  if (!name) {
    showError('请输入账号')
    return
  }
  if (!password.value) {
    showError('请输入密码')
    return
  }

  isSubmitting.value = true
  try {
    const result = pendingSelection.value
      ? await selectTenantAndLogin(challengeToken.value, selectedMainId.value)
      : await loginWithPassword(name, password.value)

    if (result.requiresTenantSelection) {
      challengeToken.value = result.challengeToken || ''
      tenantCandidates.value = result.tenantCandidates || []
      selectedMainId.value = tenantCandidates.value[0]?.mainId || ''
      if (result.message) showError(result.message)
      return
    }
    if (!result.ok || !result.token) {
      showError(result.message || t('api.auth.login_failed'))
      return
    }
    persistRemembered()
    emit('login-success', { token: result.token, username: name, profile: result.profile })
  } catch (err: any) {
    showError(err?.message || t('api.auth.login_failed'))
  } finally {
    isSubmitting.value = false
  }
}
</script>

<template>
  <div class="login-landing fixed inset-0 z-40 flex overflow-y-auto bg-[#f5f7fa]">
    <!-- 左侧背景区域（与旧华数平台登录页一致） -->
    <div
      class="login-landing-left relative hidden w-1/2 shrink-0 overflow-hidden bg-cover bg-center bg-no-repeat md:block"
      style="background-image: url('/login/nuclear-background.jpg')"
    >
      <div class="absolute inset-0 bg-gradient-to-br from-[#0052a3]/55 via-[#0066cc]/45 to-[#3385d6]/30 backdrop-blur-[2px]"></div>

      <div class="login-fade-down absolute left-10 top-10 z-10 flex items-center gap-4 text-white xl:left-12 xl:top-12">
        <div class="flex h-16 w-16 items-center justify-center rounded-2xl border border-white/20 bg-white/10 shadow-xl backdrop-blur-md">
          <img src="/login/cnpe-logo.jpg" alt="CNPE Logo" class="h-11 w-11 rounded-lg object-contain" />
        </div>
        <div class="min-w-0">
          <div class="text-lg font-bold tracking-wide xl:text-[26px] 2xl:text-[28px]">中国核电工程有限公司河北分公司</div>
          <div class="mt-1 text-xs font-light tracking-[0.18em] opacity-85 xl:text-sm">CNPE Hebei Branch</div>
        </div>
      </div>

      <div class="absolute inset-0 z-10 flex items-center justify-center">
        <div class="login-fade-up text-center text-white">
          <div class="login-float mx-auto mb-8 flex h-28 w-28 items-center justify-center rounded-full border border-white/15 bg-white/10 shadow-2xl backdrop-blur-md xl:h-32 xl:w-32">
            <img src="/reactor-icon.png" alt="华数智能平台" class="login-center-logo h-20 w-20 rounded-full bg-white object-contain p-2 shadow-inner xl:h-24 xl:w-24" />
          </div>
          <h2 class="mb-3 text-4xl font-bold tracking-tight">安全可靠</h2>
          <p class="text-xl font-light opacity-90">华数智能平台 · AI 智能应用平台</p>
        </div>
      </div>

      <div class="absolute bottom-8 left-0 z-10 w-full text-center text-sm font-medium text-white/75">
        &copy; 河北分公司设计管理部-数字化管理科.
      </div>
    </div>

    <!-- 右侧登录表单区域 -->
    <div class="relative flex min-h-screen w-full flex-col items-center justify-center px-4 py-10 sm:px-8 md:w-1/2 md:px-8 xl:px-12">
      <div class="login-brand-header mb-8 flex flex-col items-center">
        <div class="flex items-center gap-3 rounded-2xl border border-[#0066cc]/20 bg-white px-6 py-3.5 shadow-md shadow-[#0066cc]/5">
          <img src="/reactor-icon.png" alt="" class="h-10 w-10 rounded-lg object-contain" />
          <span class="text-3xl font-bold tracking-wide text-[#0052a3]">华数智能平台</span>
        </div>
      </div>

      <div class="login-card-panel relative w-full max-w-md rounded-2xl border border-gray-100 bg-white p-8 shadow-xl sm:p-10">
        <div class="text-center">
          <h1 class="text-3xl font-bold tracking-tight text-gray-900">
            {{ pendingSelection ? '选择所属组织' : '欢迎回来' }}
          </h1>
          <p class="mt-3 text-gray-500">请使用您的账号登录系统</p>
        </div>

        <Teleport to="body">
          <Transition name="login-toast-fade">
            <div
              v-if="errorMessage"
              class="login-toast fixed left-1/2 top-8 z-[120] flex -translate-x-1/2 items-center gap-2.5 rounded-xl bg-slate-900/90 px-5 py-3 text-sm font-medium text-white shadow-2xl backdrop-blur-md"
              role="alert"
            >
              <svg class="h-5 w-5 shrink-0 text-amber-400" viewBox="0 0 20 20" fill="currentColor">
                <path fill-rule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zM8.707 7.293a1 1 0 00-1.414 1.414L8.586 10l-1.293 1.293a1 1 0 101.414 1.414L10 11.414l1.293 1.293a1 1 0 00-1.414-1.414L10 8.586 8.707 7.293z" clip-rule="evenodd" />
              </svg>
              <span>{{ errorMessage }}</span>
            </div>
          </Transition>
        </Teleport>

        <Teleport to="body">
          <Transition name="login-toast-fade">
            <div
              v-if="successMessage"
              class="login-toast fixed left-1/2 top-8 z-[120] flex max-w-[92vw] -translate-x-1/2 items-center gap-2.5 rounded-xl bg-emerald-600 px-5 py-3 text-sm font-medium text-white shadow-2xl backdrop-blur-md"
              role="status"
            >
              <svg class="h-5 w-5 shrink-0 text-white" viewBox="0 0 20 20" fill="currentColor">
                <path fill-rule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zm3.707-9.293a1 1 0 00-1.414-1.414L9 10.586 7.707 9.293a1 1 0 00-1.414 1.414l2 2a1 1 0 001.414 0l4-4z" clip-rule="evenodd" />
              </svg>
              <span>{{ successMessage }}</span>
            </div>
          </Transition>
        </Teleport>

        <form class="mt-8 space-y-5" @submit.prevent="submit">
          <template v-if="!pendingSelection">
            <div>
              <label for="landing-username" class="mb-1.5 block text-sm font-medium text-gray-700">账号</label>
              <div class="relative">
                <span class="pointer-events-none absolute inset-y-0 left-0 flex items-center pl-3 text-gray-400">
                  <svg class="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z" />
                  </svg>
                </span>
                <input
                  id="landing-username"
                  v-model="username"
                  type="text"
                  autocomplete="username"
                  class="login-input block w-full rounded-xl border border-gray-300 py-3 pl-10 pr-3 text-sm text-gray-900 transition-all duration-200 placeholder:text-gray-400 hover:border-gray-400 focus:border-transparent focus:outline-none focus:ring-2 focus:ring-[#0066cc]"
                  placeholder="请输入您的账号"
                  @input="errorMessage = ''"
                />
              </div>
            </div>

            <div>
              <label for="landing-password" class="mb-1.5 block text-sm font-medium text-gray-700">密码</label>
              <div class="relative">
                <span class="pointer-events-none absolute inset-y-0 left-0 flex items-center pl-3 text-gray-400">
                  <svg class="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 15v2m-6 4h12a2 2 0 002-2v-6a2 2 0 00-2-2H6a2 2 0 00-2 2v6a2 2 0 002 2zm10-10V7a4 4 0 00-8 0v4h8z" />
                  </svg>
                </span>
                <input
                  id="landing-password"
                  v-model="password"
                  :type="showpassword ? 'text' : 'password'"
                  autocomplete="current-password"
                  class="login-input block w-full rounded-xl border border-gray-300 py-3 pl-10 pr-11 text-sm text-gray-900 transition-all duration-200 placeholder:text-gray-400 hover:border-gray-400 focus:border-transparent focus:outline-none focus:ring-2 focus:ring-[#0066cc]"
                  placeholder="请输入密码"
                  @input="errorMessage = ''"
                />
                <button
                  type="button"
                  :aria-label="showpassword ? '隐藏密码' : '显示密码'"
                  :title="showpassword ? '隐藏密码' : '显示密码'"
                  class="absolute inset-y-0 right-0 flex items-center pr-3 text-gray-400 transition-colors hover:text-[#0066cc] focus:outline-none"
                  @click="showpassword = !showpassword"
                >
                  <svg v-if="showpassword" class="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.8" d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" />
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.8" d="M2.458 12C3.732 7.943 7.523 5 12 5c4.478 0 8.268 2.943 9.542 7-1.274 4.057-5.064 7-9.542 7-4.477 0-8.268-2.943-9.542-7z" />
                  </svg>
                  <svg v-else class="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.8" d="M13.875 18.825A10.05 10.05 0 0112 19c-4.478 0-8.268-2.943-9.543-7a9.97 9.97 0 011.563-3.029m5.858.908a3 3 0 114.243 4.243M9.878 9.878l4.242 4.242M9.88 9.88l-3.29-3.29m7.532 7.532l3.29 3.29M3 3l18 18" />
                  </svg>
                </button>
              </div>
            </div>

            <div class="flex items-center justify-between">
              <label class="flex cursor-pointer select-none items-center">
                <input
                  v-model="rememberMe"
                  type="checkbox"
                  class="h-4 w-4 rounded border-gray-300 text-[#0066cc] focus:ring-[#0066cc]"
                />
                <span class="ml-2 text-sm text-gray-600">记住我</span>
              </label>
              <button
                type="button"
                class="login-link-btn text-sm font-medium text-[#0066cc] transition-colors hover:text-[#0052a3]"
                @click="showForgotModal = true"
              >
                忘记密码?
              </button>
            </div>
          </template>

          <div v-else class="space-y-2">
            <label for="landing-tenant" class="block text-sm font-medium text-gray-700">所属组织</label>
            <select
              id="landing-tenant"
              v-model="selectedMainId"
              class="block w-full rounded-xl border border-gray-300 px-3 py-3 text-sm text-gray-900 focus:border-transparent focus:outline-none focus:ring-2 focus:ring-[#0066cc]"
            >
              <option v-for="tenant in tenantCandidates" :key="tenant.mainId" :value="tenant.mainId">
                {{ tenant.orgName || tenant.mainId }}
              </option>
            </select>
            <button type="button" class="text-xs text-gray-500 hover:underline" @click="challengeToken = ''; errorMessage = ''">返回账号密码登录</button>
          </div>

          <button
            type="submit"
            :disabled="isSubmitting"
            class="login-submit-btn flex w-full items-center justify-center rounded-xl border border-transparent bg-[#0066cc] px-4 py-3 text-sm font-medium text-white shadow-lg shadow-[#0066cc]/30 transition-all duration-200 hover:bg-[#0052a3] active:scale-[0.98] disabled:cursor-not-allowed disabled:opacity-70"
          >
            <svg v-if="isSubmitting" class="mr-3 h-5 w-5 animate-spin text-white" viewBox="0 0 24 24" fill="none">
              <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4" />
              <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z" />
            </svg>
            {{ isSubmitting ? '登录中...' : pendingSelection ? '进入组织' : '登录' }}
          </button>

          <div class="pt-2 text-center">
            <p class="text-sm text-gray-500">
              还没有账号？
              <button type="button" class="login-link-btn font-medium text-[#0066cc] transition-colors hover:text-[#0052a3]" @click="showRegisterModal = true">
                {{ registrationMode === 'invite' ? t('registration.login.invite') : registrationMode === 'self' ? t('registration.login.self') : t('registration.login.fallback') }}
              </button>
            </p>
          </div>
        </form>
      </div>
    </div>

    <!-- 忘记密码（密保找回）弹窗 -->
    <ForgotPasswordDialog
      :open="showForgotModal"
      :initial-username="username"
      @close="showForgotModal = false"
      @reset-success="handleResetSuccess"
    />

    <!-- 账号注册 / 邀请码注册弹窗 -->
    <SelfRegistrationDialog
      :open="showRegisterModal"
      :initial-invite-code="initialInviteCode"
      :registration-mode="registrationMode"
      @close="showRegisterModal = false"
      @login-success="handleRegisterLoginSuccess"
      @registered="handleRegistered"
    />
  </div>
</template>

<style scoped>
@keyframes login-fade-in-down {
  from { opacity: 0; transform: translateY(-20px); }
  to { opacity: 1; transform: translateY(0); }
}
@keyframes login-fade-in-up {
  from { opacity: 0; transform: translateY(20px); }
  to { opacity: 1; transform: translateY(0); }
}
@keyframes login-float {
  0%, 100% { transform: translateY(0px); }
  50% { transform: translateY(-10px); }
}
.login-fade-down { animation: login-fade-in-down 0.5s ease-out forwards; }
.login-fade-up { animation: login-fade-in-up 0.6s ease-out forwards; }
.login-float { animation: login-float 3.5s ease-in-out infinite; }

@media (max-width: 767px) {
  .login-landing {
    background-image: linear-gradient(rgba(245, 247, 250, 0.93), rgba(245, 247, 250, 0.96)), url('/login/nuclear-background.jpg');
    background-size: cover;
    background-position: center;
  }
}

html.theme-dark .login-landing .login-card-panel.bg-white {
  background-color: #ffffff !important;
}
html.theme-dark .login-landing .login-card-panel h1,
html.theme-dark .login-landing .login-card-panel .text-gray-900,
.login-landing .login-card-panel .text-gray-900 {
  color: #111827 !important;
}
html.theme-dark .login-landing .login-card-panel label,
html.theme-dark .login-landing .login-card-panel .text-gray-700,
.login-landing .login-card-panel label,
.login-landing .login-card-panel .text-gray-700 {
  color: #374151 !important;
}
html.theme-dark .login-landing .login-card-panel .text-gray-600,
.login-landing .login-card-panel .text-gray-600 {
  color: #4b5563 !important;
}
html.theme-dark .login-landing .login-card-panel .text-gray-500,
.login-landing .login-card-panel .text-gray-500 {
  color: #6b7280 !important;
}
html.theme-dark .login-landing .login-input,
.login-landing .login-input {
  background-color: #ffffff !important;
  color: #111827 !important;
  border-color: #d1d5db !important;
}
html.theme-dark .login-landing .login-submit-btn,
.login-landing .login-submit-btn {
  background-color: #0066cc !important;
  color: #ffffff !important;
}
html.theme-dark .login-landing .login-link-btn,
.login-landing .login-link-btn {
  color: #0066cc !important;
}
html.theme-dark .login-landing .login-error-box {
  background-color: #fef2f2 !important;
  border-color: #ef4444 !important;
}
html.theme-dark .login-landing .login-error-box p,
.login-landing .login-error-box p {
  color: #b91c1c !important;
}
html.theme-dark .login-landing .login-center-logo,
.login-landing .login-center-logo {
  background-color: #ffffff !important;
}

.login-toast-fade-enter-active,
.login-toast-fade-leave-active {
  transition: opacity 0.22s ease, transform 0.22s ease;
}
.login-toast-fade-enter-from,
.login-toast-fade-leave-to {
  opacity: 0;
  transform: translate(-50%, -12px);
}

.login-landing input[type="checkbox"] {
  accent-color: #0066cc;
  border-color: #9ca3af;
}
</style>
