<script setup lang="ts">
import { t, type Locale } from '../composables/i18n'
import { formatExactTokenAmount, formatTokenAmount } from '../utils/tokenNumberFormat'
import type { TenantCandidate } from '../api/auth'

defineProps<{
  open: boolean
  loggedIn: boolean
  desktop: boolean
  rail?: boolean
  avatarUrl: string
  avatarText: string
  displayName: string
  maskedPhone: string
  accountTierLabel: string
  billingSummary: unknown
  billingSummaryLoading: boolean
  billingSummaryLoaded: boolean
  quotaRemaining: number
  quotaTotal: number
  quotaTotalLabel: string
  quotaUsedPercent: number
  quotaUsedPercentLabel: string
  availableTenants: TenantCandidate[]
  mainId: string
  switchingTenant: boolean
  adminSsoStarting: boolean
  canCreateOrganization: boolean
  canUpgradePlan: boolean
  orgName?: string
  locale: Locale
  canAccessAdmin: (tenant: TenantCandidate) => boolean
  isEnterpriseTenant: (tenant: TenantCandidate) => boolean
}>()
const emit = defineEmits<{
  (e: 'avatar-error', event: Event): void
  (e: 'profile'): void
  (e: 'usage'): void
  (e: 'switch-tenant', mainId: string): void
  (e: 'admin', mainId: string): void
  (e: 'create-organization'): void
  (e: 'billing'): void
  (e: 'personalization'): void
  (e: 'settings'): void
  (e: 'logout'): void
}>()
function formatTokenCount(value: number, locale: Locale) {
  return formatTokenAmount(value, locale)
}
</script>

<template>
        <Teleport to="body">
          <div
            v-if="open && loggedIn"
            class="account-menu-panel fixed bottom-16 z-[80] w-[284px] max-w-[calc(100vw-2rem)] rounded-xl border border-gray-200 bg-white p-2 text-[13px] text-gray-700 shadow-[0_16px_40px_-12px_rgba(15,23,42,0.2)] animate-in fade-in duration-150"
            :class="desktop || rail ? 'left-[72px]' : 'left-3'"
            data-user-menu
          >
          <div class="flex items-center gap-2.5 rounded-lg px-2.5 py-2">
            <div class="flex h-9 w-9 shrink-0 items-center justify-center overflow-hidden rounded-lg bg-[#2563eb] text-sm font-semibold text-white">
              <img v-if="avatarUrl" :src="avatarUrl" alt="" class="h-full w-full object-cover" @error="emit('avatar-error', $event)" />
              <span v-else>{{ avatarText }}</span>
            </div>
            <div class="min-w-0 flex-1">
              <div class="truncate text-sm font-semibold text-gray-900">{{ displayName }}</div>
              <div v-if="maskedPhone" class="mt-0.5 truncate text-xs text-gray-500">{{ maskedPhone }}</div>
            </div>
            <button
               type="button"
               class="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg text-gray-400 transition-colors hover:bg-gray-100 hover:text-gray-700"
               :aria-label="t('ui.edit_profile')"
               :title="t('ui.edit_profile')"
               @click.stop="emit('profile')"
             >
               <svg class="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
                 <path d="M12 20h9"/>
                 <path d="M16.5 3.5a2.12 2.12 0 0 1 3 3L7 19l-4 1 1-4Z"/>
               </svg>
             </button>
           </div>

           <div class="h-px bg-gray-100 mx-2 my-1.5"></div>

           <button
             type="button"
             class="flex w-full items-center gap-2.5 rounded-lg px-2.5 py-2 text-left transition-colors hover:bg-gray-50"
             @click="emit('usage')"
           >
             <svg class="h-4 w-4 shrink-0 text-gray-500" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><rect x="3" y="4" width="18" height="16" rx="2"/><path d="M7 15v-3M12 15V8M17 15v-5"/></svg>
             <span class="flex-1">{{ t('app.account.usage_quota') }}</span>
             <span v-if="billingSummary" class="max-w-[96px] truncate text-xs text-slate-500" :title="`${formatExactTokenAmount(quotaRemaining, locale)} Token`">{{ formatTokenCount(quotaRemaining, locale) }}</span>
             <svg class="h-3.5 w-3.5 text-gray-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="m9 18 6-6-6-6"/></svg>
           </button>

           <div class="mt-1 px-0.5 py-0.5">
             <div v-if="availableTenants.length" class="space-y-1 max-h-40 overflow-auto pr-0.5">
               <div
                 v-for="tenant in availableTenants"
                 :key="tenant.mainId"
                 class="flex min-h-[40px] w-full items-center gap-1 rounded-lg px-2.5 transition-colors"
                 :class="tenant.mainId === mainId ? 'bg-blue-50/80 text-blue-700' : 'hover:bg-gray-50 text-gray-700'"
               >
                 <button
                   type="button"
                   class="min-w-0 flex-1 py-1.5 text-left text-[13px] leading-5 disabled:cursor-wait disabled:opacity-60"
                   :disabled="switchingTenant || adminSsoStarting"
                   @click="emit('switch-tenant', tenant.mainId)"
                 >
                   <span class="block truncate font-medium">{{ tenant.orgName || tenant.mainId }}</span>
                 </button>
                 <button
                   v-if="canAccessAdmin(tenant)"
                   type="button"
                   class="flex h-8 shrink-0 items-center gap-1 rounded-md px-2 text-xs font-medium text-slate-500 transition-colors hover:bg-white hover:text-blue-600 disabled:cursor-wait disabled:opacity-50"
                   :aria-label="t('ui.enter_tenant_admin', { org: tenant.orgName || tenant.mainId })"
                   :title="t('ui.enter_tenant_admin', { org: tenant.orgName || tenant.mainId })"
                   :disabled="switchingTenant || adminSsoStarting"
                   @click.stop="emit('admin', tenant.mainId)"
                 >
                   <svg class="h-3.5 w-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
                     <rect x="3" y="4" width="18" height="14" rx="2"/>
                     <path d="M8 21h8M12 18v3M7 9h4M7 13h7"/>
                   </svg>
                   <span>{{ t('ui.admin_short') }}</span>
                 </button>
               </div>
             </div>
             <button
               v-if="canCreateOrganization"
               type="button"
               class="mt-1 flex min-h-[36px] w-full items-center gap-2 rounded-lg px-2.5 text-left text-[13px] font-medium text-blue-600 transition-colors hover:bg-blue-50"
               @click="emit('create-organization')"
             >
               <svg class="h-4 w-4 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
                 <path d="M12 5v14M5 12h14"/>
               </svg>
               {{ t('ui.create_enterprise') }}
             </button>
           </div>

           <div class="h-px bg-gray-100 mx-2 my-1.5"></div>
           <button v-if="canUpgradePlan" @click="emit('billing')" class="flex w-full items-center gap-2.5 rounded-lg px-2.5 py-2 text-left transition-colors hover:bg-gray-50">
             <svg class="h-4 w-4 shrink-0 text-gray-500" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect width="20" height="14" x="2" y="5" rx="2"/><line x1="2" x2="22" y1="10" y2="10"/></svg>
             {{ t('app.account.upgrade') }}
           </button>
           <button class="flex w-full items-center gap-2.5 rounded-lg px-2.5 py-2 text-left transition-colors hover:bg-gray-50" @click="emit('profile')">
             <svg class="h-4 w-4 shrink-0 text-gray-500" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
               <path d="M20 21a8 8 0 0 0-16 0"/>
               <circle cx="12" cy="7" r="4"/>
             </svg>
             {{ t('ui.edit_profile') }}
           </button>
          <button class="flex w-full items-center gap-2.5 rounded-lg px-2.5 py-2 text-left transition-colors hover:bg-gray-50" @click="emit('personalization')">
            <svg class="h-4 w-4 shrink-0 text-gray-500" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
              <circle cx="12" cy="12" r="8"/>
              <circle cx="12" cy="12" r="3"/>
              
              
              
            </svg>
            {{ t('app.account.personalization') }}
          </button>
          <button
            v-if="desktop"
            class="flex w-full items-center gap-2.5 rounded-lg px-2.5 py-2 text-left transition-colors hover:bg-gray-50"
            @click="emit('settings')"
          >
            <svg class="h-4 w-4 shrink-0 text-gray-500" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
              <circle cx="12" cy="12" r="3"/>
              <path d="M19.4 15a1.7 1.7 0 0 0 .34 1.88l.06.06-2.83 2.83-.06-.06A1.7 1.7 0 0 0 15 19.4a1.7 1.7 0 0 0-1 .6 1.7 1.7 0 0 0-.4 1.1V21h-4v-.09A1.7 1.7 0 0 0 8.6 19.4a1.7 1.7 0 0 0-1.88.34l-.06.06-2.83-2.83.06-.06A1.7 1.7 0 0 0 4.6 15a1.7 1.7 0 0 0-.6-1 1.7 1.7 0 0 0-1.1-.4H3v-4h.09A1.7 1.7 0 0 0 4.6 8.6a1.7 1.7 0 0 0-.34-1.88l-.06-.06 2.83-2.83.06.06A1.7 1.7 0 0 0 9 4.6a1.7 1.7 0 0 0 1-.6 1.7 1.7 0 0 0 .4-1.1V3h4v.09A1.7 1.7 0 0 0 15.4 4.6a1.7 1.7 0 0 0 1.88-.34l.06-.06 2.83 2.83-.06.06A1.7 1.7 0 0 0 19.4 9c.18.37.39.7.6 1 .26.35.4.77.4 1.2v1.6c0 .43-.14.85-.4 1.2-.21.3-.42.63-.6 1Z"/>
            </svg>
            {{ t('app.account.settings') }}
          </button>
          <div class="h-px bg-gray-100 mx-2 my-1.5"></div>
          <button class="flex w-full items-center gap-2.5 rounded-lg px-2.5 py-2 text-left font-medium text-red-600 transition-colors hover:bg-red-50" @click="emit('logout')">
            <svg class="h-4 w-4 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M21 12H9"/></svg>
            {{ t('app.account.logout') }}
          </button>
          </div>
        </Teleport>
</template>

<style scoped>
:global(html.theme-dark:not(.platform-windows) [data-user-menu] button:is(:hover, :focus-visible)) {
  background-color: #253044 !important;
}
:global(html.theme-dark:not(.platform-windows) [data-user-menu] button:focus-visible) {
  outline: 2px solid #93c5fd;
  outline-offset: 2px;
}
:global(html.theme-dark:not(.platform-windows) [data-user-menu] button.bg-blue-50:is(:hover, :focus-visible)),
:global(html.theme-dark:not(.platform-windows) [data-user-menu] button[class*="hover:bg-blue-"]:is(:hover, :focus-visible)) {
  background-color: #1e3a5f !important;
}
:global(html.theme-dark:not(.platform-windows) [data-user-menu] button[class*="hover:bg-red-"]) {
  color: #fda4af;
}
:global(html.theme-dark:not(.platform-windows) [data-user-menu] button[class*="hover:bg-red-"]:is(:hover, :focus-visible)) {
  background-color: #462b39 !important;
}
</style>
