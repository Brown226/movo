<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { updateUserProfile, uploadUserAvatar, type UserProfile } from '../../api/auth'
import { t } from '../../composables/i18n'
import AccountPasswordSection from '../AccountPasswordSection.vue'
import SecurityQuestionsForm from '../SecurityQuestionsForm.vue'

const props = defineProps<{ token: string; profile: UserProfile | null }>()
const emit = defineEmits<{ (e: 'updated', profile: UserProfile): void }>()

const name = ref('')
const errorMessage = ref('')
const savedTip = ref('')
const isSaving = ref(false)
const isUploading = ref(false)
const showSecurityForm = ref(false)
const securitySavedTip = ref(false)
const passwordChangedTip = ref(false)
const fileInput = ref<HTMLInputElement | null>(null)
let savedTipTimer: ReturnType<typeof setTimeout> | undefined

function syncName(): void {
  name.value = String(props.profile?.name || '').replace(/^1[3-9]\d{9}$/, '')
}
watch(() => props.profile?.name, syncName, { immediate: true })

function clearSavedTip(): void {
  if (savedTipTimer) clearTimeout(savedTipTimer)
  savedTipTimer = undefined
  savedTip.value = ''
}

function flashSaved(message: string): void {
  clearSavedTip()
  savedTip.value = message
  savedTipTimer = setTimeout(clearSavedTip, 3000)
}

const maskedPhone = computed(() => {
  const phone = String(props.profile?.phone || '').replace(/\D/g, '')
  return /^1[3-9]\d{9}$/.test(phone) ? `${phone.slice(0, 3)}****${phone.slice(-4)}` : ''
})

const avatarText = computed(() => name.value.trim().slice(0, 1) || t('profile.default_avatar_char'))

const accountRows = computed(() => [
  { label: t('prefs.account.login_account'), value: props.profile?.username || '—' },
  { label: t('prefs.account.org'), value: props.profile?.orgName || '—' },
  { label: t('prefs.account.phone'), value: maskedPhone.value || t('prefs.account.not_bound') },
])

function chooseAvatar(): void {
  fileInput.value?.click()
}

async function handleAvatarChange(event: Event): Promise<void> {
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
  flashSaved(t('prefs.account.avatar_updated'))
}

async function handleSave(): Promise<void> {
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
  flashSaved(t('prefs.account.saved'))
}

function onPasswordChanged(): void {
  passwordChangedTip.value = true
}

function onSecuritySaved(): void {
  showSecurityForm.value = false
  securitySavedTip.value = true
}

watch(() => props.token, () => {
  passwordChangedTip.value = false
  securitySavedTip.value = false
  showSecurityForm.value = false
})
</script>

<template>
  <div class="space-y-4">
    <section class="rounded-2xl border border-[var(--app-border)] bg-[var(--app-surface)] p-4">
      <div class="mb-4">
        <div class="text-sm font-semibold text-[var(--app-text)]">{{ t('prefs.account.profile_title') }}</div>
        <div class="mt-0.5 text-xs text-[var(--app-text-muted)]">{{ t('prefs.account.profile_desc') }}</div>
      </div>

      <form class="space-y-4" @submit.prevent="handleSave">
        <div class="flex items-center gap-4">
          <button
            type="button"
            class="group relative h-16 w-16 shrink-0 rounded-2xl bg-[#2563eb] text-xl font-semibold text-white disabled:cursor-wait"
            :disabled="isUploading"
            :aria-label="t('profile.avatar')"
            @click="chooseAvatar"
          >
            <img v-if="profile?.avatar" :src="profile.avatar" :alt="t('profile.avatar_alt')" class="h-full w-full rounded-2xl object-cover" />
            <span v-else class="flex h-full w-full items-center justify-center">{{ avatarText }}</span>
            <span class="absolute -bottom-1.5 -right-1.5 flex h-6 w-6 items-center justify-center rounded-full border-2 border-[var(--app-surface)] bg-slate-700 text-white">
              <svg v-if="!isUploading" class="h-3 w-3" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" aria-hidden="true">
                <path d="M14.5 4h-5L8 6H5a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-3l-1.5-2z"/>
                <circle cx="12" cy="13" r="3"/>
              </svg>
              <span v-else class="text-[10px]">…</span>
            </span>
          </button>
          <div class="min-w-0">
            <div class="truncate text-sm font-semibold text-[var(--app-text)]">{{ name || profile?.name || '—' }}</div>
            <div class="mt-1 text-xs text-[var(--app-text-muted)]">{{ t('profile.avatar_hint') }}</div>
          </div>
          <input ref="fileInput" type="file" accept="image/jpeg,image/png,image/webp" class="hidden" @change="handleAvatarChange" />
        </div>

        <div class="space-y-1.5">
          <label class="text-xs font-medium text-[var(--app-text-secondary)]">{{ t('profile.username_label') }}</label>
          <input
            v-model="name"
            type="text"
            maxlength="64"
            class="h-10 w-full rounded-xl border border-[var(--app-border-strong)] bg-[var(--app-surface)] px-3 text-sm text-[var(--app-text)] outline-none transition-colors focus:border-[#2563eb] focus:ring-2 focus:ring-[#2563eb]/10"
            :placeholder="t('profile.username_placeholder')"
          />
        </div>

        <dl class="grid gap-2 rounded-xl bg-[var(--app-surface-2)] px-3.5 py-3 text-xs sm:grid-cols-3">
          <div v-for="row in accountRows" :key="row.label" class="min-w-0">
            <dt class="text-[var(--app-text-muted)]">{{ row.label }}</dt>
            <dd class="mt-0.5 truncate font-medium text-[var(--app-text-secondary)]">{{ row.value }}</dd>
          </div>
        </dl>

        <p v-if="errorMessage" class="rounded-xl bg-rose-50 px-3 py-2 text-xs text-rose-600">{{ errorMessage }}</p>
        <div class="flex items-center justify-end gap-3">
          <span v-if="savedTip" class="text-xs text-emerald-600">{{ savedTip }}</span>
          <button
            type="submit"
            class="h-9 rounded-xl bg-[#2563eb] px-4 text-sm font-semibold text-white transition-colors hover:bg-[#1d4ed8] disabled:cursor-not-allowed disabled:opacity-60"
            :disabled="isSaving || isUploading"
          >
            {{ isSaving ? t('profile.saving') : t('profile.save_btn') }}
          </button>
        </div>
      </form>
    </section>

    <section class="rounded-2xl border border-[var(--app-border)] bg-[var(--app-surface)] p-4">
      <div class="mb-2">
        <div class="text-sm font-semibold text-[var(--app-text)]">{{ t('prefs.account.password_title') }}</div>
        <div class="mt-0.5 text-xs text-[var(--app-text-muted)]">{{ t('prefs.account.password_desc') }}</div>
      </div>
      <div class="account-security-embed">
        <AccountPasswordSection :token="token" @changed="onPasswordChanged" />
      </div>
      <p v-if="passwordChangedTip" class="mt-3 rounded-xl bg-emerald-50 px-3 py-2 text-xs text-emerald-700">{{ t('prefs.account.password_changed') }}</p>
    </section>

    <section class="rounded-2xl border border-[var(--app-border)] bg-[var(--app-surface)] p-4">
      <div class="flex items-start justify-between gap-3">
        <div class="min-w-0">
          <div class="text-sm font-semibold text-[var(--app-text)]">{{ t('prefs.account.security_title') }}</div>
          <div class="mt-0.5 text-xs text-[var(--app-text-muted)]">{{ t('prefs.account.security_desc') }}</div>
        </div>
        <button
          v-if="!showSecurityForm"
          type="button"
          class="shrink-0 rounded-xl border border-[var(--app-border-strong)] bg-[var(--app-surface)] px-3 py-1.5 text-xs font-medium text-[var(--app-text-secondary)] transition-colors hover:border-[#2563eb]/50 hover:text-[#2563eb]"
          @click="showSecurityForm = true; securitySavedTip = false"
        >
          {{ t('prefs.account.security_cta') }}
        </button>
      </div>
      <p v-if="securitySavedTip" class="mt-3 rounded-xl bg-emerald-50 px-3 py-2 text-xs text-emerald-700">{{ t('prefs.account.security_saved') }}</p>
      <div v-if="showSecurityForm" class="account-security-embed">
        <SecurityQuestionsForm :token="token" @cancel="showSecurityForm = false" @saved="onSecuritySaved" />
      </div>
    </section>
  </div>
</template>

<style scoped>
.account-security-embed :deep(.mt-5) {
  margin-top: 0;
  border-top: 0;
  padding-top: 0;
}
.account-security-embed :deep(.text-slate-900) {
  color: var(--app-text);
}
.account-security-embed :deep(.text-slate-700),
.account-security-embed :deep(.text-slate-600) {
  color: var(--app-text-secondary);
}
.account-security-embed :deep(.text-slate-500) {
  color: var(--app-text-muted);
}
html.theme-dark .account-security-embed :deep(.sec-form-input) {
  background-color: var(--app-surface) !important;
  color: var(--app-text) !important;
  border-color: var(--app-border-strong);
}
</style>