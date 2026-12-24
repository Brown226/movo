<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { fetchMySecurityQuestions, securityErrorText, updateMySecurityQuestions } from '../api/securityQuestions'
import { createSecurityFormState, validateSecurityForm, type SecurityFormState } from '../utils/securityQuestions'
import SecurityQuestionsFields from './login/SecurityQuestionsFields.vue'

const props = defineProps<{ token: string }>()
const emit = defineEmits<{ cancel: []; saved: [] }>()

const currentPassword = ref('')
const secForm = ref<SecurityFormState>(createSecurityFormState())
const loadingInit = ref(true)
const busy = ref(false)
const error = ref('')
const initialized = ref(false)
let alive = true

onMounted(async () => {
  try {
    const res = await fetchMySecurityQuestions(props.token)
    if (!alive) return
    secForm.value = createSecurityFormState(res.questions)
  } catch {
    // 加载已有问题失败时仍允许用户重新设置并提交
  } finally {
    if (alive) {
      loadingInit.value = false
      initialized.value = true
    }
  }
})

onBeforeUnmount(() => { alive = false })

async function submit() {
  if (busy.value) return
  error.value = ''
  if (!currentPassword.value) {
    error.value = '请输入当前登录密码以验证身份'
    return
  }
  const check = validateSecurityForm(secForm.value)
  if ('message' in check) {
    error.value = check.message
    return
  }
  busy.value = true
  try {
    await updateMySecurityQuestions(props.token, currentPassword.value, check.payload)
    currentPassword.value = ''
    emit('saved')
  } catch (cause) {
    error.value = securityErrorText(cause)
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <form class="mt-4 space-y-4" @submit.prevent="submit">
    <p class="text-xs leading-relaxed text-slate-500">
      设置 2 个密保问题后，可在登录页点击“忘记密码”自助重置密码，无需等待管理员处理。
    </p>
    <p v-if="loadingInit" class="text-xs text-slate-400">正在加载当前密保配置…</p>
    <template v-if="initialized">
      <div class="space-y-1">
        <label for="sec-current-password" class="block text-sm font-medium text-slate-700">当前登录密码</label>
        <input
          id="sec-current-password"
          v-model="currentPassword"
          type="password"
          autocomplete="current-password"
          maxlength="128"
          placeholder="验证身份后保存密保"
          :disabled="busy"
          class="sec-form-input min-h-[44px] w-full rounded-xl border border-slate-200 bg-white px-3 text-slate-900 outline-none focus:border-blue-500"
        />
      </div>
      <SecurityQuestionsFields v-model="secForm" :disabled="busy" id-prefix="profile-sec" />
      <p v-if="error" role="alert" class="rounded-xl bg-red-50 px-3 py-2 text-sm text-red-600">{{ error }}</p>
      <div class="flex gap-2">
        <button
          type="button"
          :disabled="busy"
          class="min-h-[44px] flex-1 rounded-xl border border-slate-200 text-sm text-slate-700"
          @click="emit('cancel')"
        >取消</button>
        <button
          type="submit"
          :disabled="busy"
          class="min-h-[44px] flex-1 rounded-xl bg-blue-600 text-sm font-semibold text-white disabled:opacity-50"
        >{{ busy ? '保存中…' : '保存密保问题' }}</button>
      </div>
    </template>
  </form>
</template>

<style scoped>
.sec-form-input {
  background-color: #ffffff !important;
  color: #0f172a !important;
}
</style>
