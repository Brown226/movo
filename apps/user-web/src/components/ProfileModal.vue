<script setup lang="ts">
import { ref, watch } from 'vue'
import { updateUserProfile, uploadUserAvatar, type UserProfile } from '../api/auth'
import { t } from '../composables/i18n'
import AccountPasswordSection from './AccountPasswordSection.vue'
import SecurityQuestionsForm from './SecurityQuestionsForm.vue'

const props = defineProps<{
  open: boolean
  token: string
  profile: UserProfile | null
}>()

const emit = defineEmits<{
  (e: 'close'): void
  (e: 'updated', profile: UserProfile): void
}>()

const name = ref('')
const section = ref<'main' | 'password' | 'security'>('main')
const securitySavedTip = ref(false)
const errorMessage = ref('')
const isSaving = ref(false)
const isUploading = ref(false)
const fileInput = ref<HTMLInputElement | null>(null)

watch(
  () => props.open,
  (open) => {
    if (!open) return
    section.value = 'main'
    securitySavedTip.value = false
    name.value = String(props.profile?.name || '').replace(/^1[3-9]\d{9}$/, '')
    errorMessage.value = ''
  },
)

watch(() => props.token, token => {
  if (!token && props.open) emit('close')
})

function maskedPhone() {
  const phone = String(props.profile?.phone || '').replace(/\D/g, '')
  return /^1[3-9]\d{9}$/.test(phone) ? `${phone.slice(0, 3)}****${phone.slice(-4)}` : ''
}

function avatarText() {
  return name.value.trim().slice(0, 1) || t('profile.default_avatar_char')
}

function chooseAvatar() {
  fileInput.value?.click()
}

async function handleAvatarChange(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  if (!file) return
  errorMessage.value = ''
  isUploading.value = true
  const result = await uploadUserAvatar(props.token, file)
  isUploading.value = false
  if (!result.ok || !result.data) {
    errorMessage.value = result.message || t('api.auth.upload_avatar_failed')
    return
  }
  emit('updated', result.data)
}

async function handleSave() {
  const value = name.value.trim()
  if (!value) {
    errorMessage.value = t('profile.name_empty')
    return
  }
  errorMessage.value = ''
  isSaving.value = true
  const result = await updateUserProfile(props.token, value)
  isSaving.value = false
  if (!result.ok || !result.data) {
    errorMessage.value = result.message || t('api.auth.update_profile_failed')
    return
  }
  emit('updated', result.data)
  emit('close')
}
</script>

<template>
  <div v-if="open" class="fixed inset-0 z-[100] flex items-center justify-center bg-slate-900/40 p-4" @click.self="emit('close')">
    <div class="max-h-[calc(100dvh-32px)] w-full max-w-md overflow-y-auto rounded-2xl bg-[var(--app-surface)] p-6 shadow-2xl">
      <div class="flex items-start justify-between gap-4">
        <div>
          <h2 class="text-lg font-semibold text-[var(--app-text)]">{{ t('profile.modal_title') }}</h2>
          <p class="mt-1 text-xs text-[var(--app-text-muted)]">{{ t('profile.subtitle') }}</p>
        </div>
        <button type="button" class="-mr-1 rounded-lg p-1.5 text-slate-400 transition-colors hover:bg-slate-100 hover:text-slate-700" :aria-label="t('ui.close')" @click="emit('close')">
          <svg class="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
            <path d="M18 6 6 18M6 6l12 12"/>
          </svg>
        </button>
      </div>

      <template v-if="section === 'main'">
        <div class="mt-5 flex items-center gap-4">
          <button type="button" class="group relative h-16 w-16 shrink-0 rounded-2xl bg-[#2563eb] text-xl font-semibold text-white" :disabled="isUploading" @click="chooseAvatar">
            <img v-if="profile?.avatar" :src="profile.avatar" :alt="t('profile.avatar_alt')" class="h-full w-full rounded-2xl object-cover" />
            <span v-else class="flex h-full w-full items-center justify-center">{{ avatarText() }}</span>
            <span class="absolute -bottom-1.5 -right-1.5 flex h-6 w-6 items-center justify-center rounded-full border-2 border-[var(--app-surface)] bg-slate-700 text-white">
              <svg v-if="!isUploading" class="h-3 w-3" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" aria-hidden="true">
                <path d="M14.5 4h-5L8 6H5a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-3l-1.5-2z"/>
                <circle cx="12" cy="13" r="3"/>
              </svg>
            </span>
          </button>
          <div class="min-w-0">
            <div class="truncate text-sm font-semibold text-[var(--app-text)]">{{ name || profile?.name }}</div>
            <div class="mt-1 text-xs text-[var(--app-text-muted)]">{{ t('profile.avatar_hint') }}</div>
          </div>
          <input ref="fileInput" type="file" accept="image/jpeg,image/png,image/webp" class="hidden" @change="handleAvatarChange" />
        </div>

        <form class="mt-5 space-y-4" @submit.prevent="handleSave">
          <div class="space-y-1.5">
            <label class="text-xs font-medium text-[var(--app-text-secondary)]">{{ t('profile.username_label') }}</label>
            <input v-model="name" type="text" maxlength="64" class="h-10 w-full rounded-xl border border-[var(--app-border-strong)] bg-[var(--app-surface)] px-3 text-sm text-[var(--app-text)] outline-none transition-colors focus:border-[#2563eb] focus:ring-2 focus:ring-[#2563eb]/10" :placeholder="t('profile.username_placeholder')" />
          </div>

          <div v-if="maskedPhone()" class="space-y-1.5">
            <label class="text-xs font-medium text-[var(--app-text-secondary)]">{{ t('profile.phone_label') }}</label>
            <div class="flex h-10 items-center rounded-xl bg-[var(--app-surface-2)] px-3 text-sm text-[var(--app-text-muted)]">{{ maskedPhone() }}</div>
          </div>

          <p v-if="errorMessage" class="rounded-xl bg-rose-50 px-3 py-2 text-xs text-rose-600">{{ errorMessage }}</p>

          <div class="flex justify-end gap-2.5 pt-1">
            <button type="button" class="h-10 rounded-xl border border-[var(--app-border)] bg-[var(--app-surface)] px-4 text-sm font-medium text-[var(--app-text-secondary)] transition-colors hover:bg-[var(--app-surface-2)]" @click="emit('close')">{{ t('ui.cancel') }}</button>
            <button type="submit" class="h-10 rounded-xl bg-[#2563eb] px-5 text-sm font-semibold text-white transition-colors hover:bg-[#1d4ed8] disabled:cursor-not-allowed disabled:opacity-60" :disabled="isSaving || isUploading">
              {{ isSaving ? t('profile.saving') : t('profile.save_btn') }}
            </button>
          </div>
        </form>

        <div class="mt-5 border-t border-[var(--app-border)] pt-4">
          <div class="mb-2 px-1 text-xs font-medium text-[var(--app-text-muted)]">{{ t('profile.security_section') }}</div>
          <div class="space-y-1">
            <button type="button" class="flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-left transition-colors hover:bg-[var(--app-surface-2)]" @click="section = 'password'">
              <svg class="h-4 w-4 shrink-0 text-slate-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="4" y="10" width="16" height="10" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3"/></svg>
              <span class="min-w-0 flex-1">
                <span class="block text-sm font-medium text-[var(--app-text)]">{{ t('password.title') }}</span>
                <span class="block text-xs text-[var(--app-text-muted)]">{{ t('profile.password_subtitle') }}</span>
              </span>
              <svg class="h-4 w-4 shrink-0 text-slate-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="m9 18 6-6-6-6"/></svg>
            </button>

            <button type="button" class="flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-left transition-colors hover:bg-[var(--app-surface-2)]" @click="section = 'security'">
              <svg class="h-4 w-4 shrink-0 text-slate-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3l8 4v5c0 5-8 9-8 9s-8-4-8-9V7l8-4z"/><path d="m9 12 2 2 4-4"/></svg>
              <span class="min-w-0 flex-1">
                <span class="block text-sm font-medium text-[var(--app-text)]">密保问题设置</span>
                <span class="block text-xs text-[var(--app-text-muted)]">{{ t('profile.security_subtitle') }}</span>
              </span>
              <svg class="h-4 w-4 shrink-0 text-slate-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="m9 18 6-6-6-6"/></svg>
            </button>
          </div>

          <p v-if="securitySavedTip" class="mt-3 rounded-xl bg-emerald-50 px-3 py-2 text-xs text-emerald-700">
            密保问题已保存。之后忘记密码可在登录页点击“忘记密码”自助重置。
          </p>
        </div>
      </template>

      <div v-else-if="section === 'password'" class="mt-5">
        <button type="button" class="mb-4 inline-flex items-center gap-1.5 text-xs font-medium text-[var(--app-text-muted)] transition-colors hover:text-[#2563eb]" @click="section = 'main'">
          <svg class="h-3.5 w-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="m15 18-6-6 6-6"/></svg>
          {{ t('profile.back') }}
        </button>
        <AccountPasswordSection :token="token" @changed="emit('close')" />
      </div>

      <div v-else class="mt-5">
        <button type="button" class="mb-4 inline-flex items-center gap-1.5 text-xs font-medium text-[var(--app-text-muted)] transition-colors hover:text-[#2563eb]" @click="section = 'main'">
          <svg class="h-3.5 w-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="m15 18-6-6 6-6"/></svg>
          {{ t('profile.back') }}
        </button>
        <SecurityQuestionsForm :token="token" @cancel="section = 'main'" @saved="section = 'main'; securitySavedTip = true" />
      </div>
    </div>
  </div>
</template>
