<script setup lang="ts">
import { ref, watch } from 'vue'
import { fetchInvitation, registerWithInvitation } from '../../api/invitations'
import { t } from '../../composables/i18n'
import { createSecurityFormState, validateSecurityForm, type SecurityFormState, type SecurityQuestionPair } from '../../utils/securityQuestions'
import { fetchEmailRecoveryEnabled } from '../../api/passwordEmailRecovery'
import SecurityQuestionsFields from './SecurityQuestionsFields.vue'

const props = defineProps<{ initialCode?: string }>()
const emit = defineEmits<{ (event: 'success', username: string): void }>()
const code = ref(props.initialCode || '')
const orgName = ref('')
const loginName = ref('')
const name = ref('')
const email = ref('')
const password = ref('')
const confirmation = ref('')
const secForm = ref<SecurityFormState>(createSecurityFormState())
const emailEnabled = ref(false)
const optionsLoading = ref(true)
const error = ref('')
const loading = ref(false)

void fetchEmailRecoveryEnabled(true).then((enabled) => {
  emailEnabled.value = enabled
}).finally(() => {
  optionsLoading.value = false
})

watch(() => props.initialCode, value => { if (value) code.value = value }, { immediate: true })

async function inspectCode() {
  orgName.value = ''
  error.value = ''
  if (!code.value.trim()) return
  try {
    const detail = await fetchInvitation(code.value.trim())
    orgName.value = detail.orgName
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : t('invite.invalid')
  }
}

watch(code, () => { orgName.value = '' })
if (code.value) void inspectCode()

async function submit() {
  error.value = ''
  if (!code.value.trim() || !loginName.value.trim() || !name.value.trim()) {
    error.value = t('invite.required')
    return
  }
  const trimmedEmail = email.value.trim()
  if (emailEnabled.value && !trimmedEmail) {
    error.value = '请填写正确的邮箱地址（用于找回密码）'
    return
  }
  if (trimmedEmail && (trimmedEmail.length > 128 || !/^[^@\s]{1,64}@[^@\s]{1,62}$/.test(trimmedEmail))) {
    error.value = '邮箱格式不正确，请检查后重试'
    return
  }
  if (password.value.length < 10 || password.value !== confirmation.value) {
    error.value = t('invite.password_rule')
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
  loading.value = true
  try {
    await registerWithInvitation(code.value.trim(), {
      loginName: loginName.value.trim(),
      name: name.value.trim(),
      email: trimmedEmail,
      password: password.value,
      securityQuestions,
    })
    emit('success', loginName.value.trim())
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : t('invite.invalid')
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <form novalidate class="mt-6 space-y-4" @submit.prevent="submit">
    <div v-if="orgName" class="rounded-xl bg-blue-50 px-4 py-3 text-sm text-blue-800">{{ t('invite.join_org', { org: orgName }) }}</div>
    <label class="block text-sm text-slate-700">{{ t('invite.code') }}
      <div class="mt-1 flex gap-2"><input v-model="code" required class="min-w-0 flex-1 rounded-xl border border-slate-300 px-3 py-2" /><button type="button" class="rounded-xl border px-3" :disabled="loading" @click="inspectCode">{{ t('invite.verify') }}</button></div>
    </label>
    <label class="block text-sm text-slate-700">{{ t('invite.username') }}<input v-model="loginName" required autocomplete="username" class="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2" /></label>
    <label class="block text-sm text-slate-700">{{ t('invite.name') }}<input v-model="name" required autocomplete="name" class="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2" /></label>
    <label class="block text-sm text-slate-700">{{ t('invite.email') }}<span v-if="emailEnabled" class="text-rose-500">*</span><span v-else class="ml-1 text-xs text-slate-400">（选填）</span><input v-model="email" type="text" inputmode="email" :placeholder="emailEnabled ? '用于找回密码，支持内网邮箱' : '选填，留空不影响注册'" class="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2" /></label>
    <label class="block text-sm text-slate-700">{{ t('invite.password') }}<input v-model="password" type="password" required autocomplete="new-password" class="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2" /></label>
    <label class="block text-sm text-slate-700">{{ t('invite.confirm_password') }}<input v-model="confirmation" type="password" required autocomplete="new-password" class="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2" /></label>
    <SecurityQuestionsFields v-if="!emailEnabled" v-model="secForm" :disabled="loading" id-prefix="invite-sec" />
    <p v-if="error" role="alert" class="text-sm text-red-600">{{ error }}</p>
    <button type="submit" :disabled="loading || optionsLoading" class="w-full rounded-xl bg-blue-600 px-4 py-3 font-semibold text-white disabled:opacity-50">{{ loading ? t('invite.submitting') : t('invite.register') }}</button>
  </form>
</template>
