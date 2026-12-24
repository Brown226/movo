<template>
  <div class="login-page">
    <div class="login-backdrop" aria-hidden="true">
      <span class="login-orb login-orb--one"></span>
      <span class="login-orb login-orb--two"></span>
      <span class="login-orb login-orb--three"></span>
      <span class="login-grid"></span>
    </div>

    <div class="login-shell">
      <section class="login-hero">
        <div class="hero-top">
          <div class="hero-logo">
            <img :src="movoLogo" :alt="t('legacy.movo_agent_console')" />
          </div>
          <span class="hero-eyebrow">{{ t('adminLogin.eyebrow') }}</span>
        </div>

        <div class="hero-body">
          <h1>{{ t('legacy.movo_agent_console') }}</h1>
          <p class="hero-desc">{{ t('legacy.manage_organizations_models_and_process_configurations_to_ensure_stable') }}</p>

          <ul class="hero-points">
            <li>
              <span class="point-icon"><n-icon :size="19"><BusinessOutline /></n-icon></span>
              <span class="point-copy">
                <strong>{{ t('adminLogin.feature_org') }}</strong>
                <small>{{ t('adminLogin.feature_org_desc') }}</small>
              </span>
            </li>
            <li>
              <span class="point-icon"><n-icon :size="19"><LayersOutline /></n-icon></span>
              <span class="point-copy">
                <strong>{{ t('adminLogin.feature_model') }}</strong>
                <small>{{ t('adminLogin.feature_model_desc') }}</small>
              </span>
            </li>
            <li>
              <span class="point-icon"><n-icon :size="19"><AnalyticsOutline /></n-icon></span>
              <span class="point-copy">
                <strong>{{ t('adminLogin.feature_audit') }}</strong>
                <small>{{ t('adminLogin.feature_audit_desc') }}</small>
              </span>
            </li>
          </ul>
        </div>

        <aside class="hero-foot">
          <span class="hero-status-dot"></span>
          <span>{{ t('adminLogin.footer_note') }}</span>
        </aside>
      </section>

      <section class="login-card">
        <header class="card-head">
          <div class="card-badge"><n-icon :size="22"><ShieldCheckmarkOutline /></n-icon></div>
          <h2>{{ t('legacy.admin_login') }}</h2>
          <p>{{ t('adminLogin.subtitle') }}</p>
        </header>

        <n-form class="login-form" label-placement="top" :show-feedback="false" @submit.prevent="handleLogin">
          <n-form-item :label="t('legacy.username_email')">
            <n-input
              v-model:value="form.username"
              size="large"
              :placeholder="t('legacy.please_enter_your_username')"
              @keydown.enter.prevent="handleLogin"
            >
              <template #prefix>
                <n-icon :size="18" class="field-icon"><PersonOutline /></n-icon>
              </template>
            </n-input>
          </n-form-item>
          <n-form-item :label="t('legacy.password')">
            <n-input
              v-model:value="form.password"
              size="large"
              type="password"
              show-password-on="click"
              :placeholder="t('legacy.enter_password')"
              @keydown.enter.prevent="handleLogin"
            >
              <template #prefix>
                <n-icon :size="18" class="field-icon"><LockClosedOutline /></n-icon>
              </template>
            </n-input>
          </n-form-item>
          <n-button class="login-submit" block type="primary" size="large" :loading="loading" attr-type="submit">
            <template #icon>
              <n-icon><ArrowForwardOutline /></n-icon>
            </template>
            {{ t('legacy.sign_in_3481b81') }}
          </n-button>
        </n-form>

        <footer class="card-foot">
          <n-icon :size="15"><ShieldCheckmarkOutline /></n-icon>
          <span>{{ t('adminLogin.security_note') }}</span>
        </footer>
      </section>
    </div>

    <n-modal
      v-model:show="tenantModalVisible"
      preset="card"
      class="tenant-modal"
      :bordered="false"
      :mask-closable="false"
      :title="t('legacy.please_select_an_organization_to_enter')"
      style="width: min(520px, calc(100vw - 32px))"
    >
      <p class="tenant-hint">{{ t('adminLogin.tenant_hint') }}</p>
      <div class="tenant-list">
        <button
          v-for="candidate in tenantCandidates"
          :key="candidate.mainId"
          class="tenant-option"
          type="button"
          :disabled="selectingTenant"
          @click="handleTenantSelect(candidate)"
        >
          <span class="tenant-avatar">{{ orgInitial(candidate) }}</span>
          <span class="tenant-copy">
            <strong>{{ candidate.orgName || t('legacy.unnamed_organization') }}</strong>
            <small>{{ candidate.roleName || t('legacy.organization_administrator') }}</small>
          </span>
          <span class="tenant-action">
            <n-spin v-if="selectingMainId === candidate.mainId" :size="16" />
            <n-icon v-else :size="18"><ChevronForwardOutline /></n-icon>
          </span>
        </button>
      </div>
      <div v-if="!tenantCandidates.length" class="tenant-empty">{{ t('legacy.no_organizations_available_please_sign_in_again') }}</div>
      <template #footer>
        <div class="tenant-footer">
          <n-button :disabled="selectingTenant" @click="resetTenantSelection">{{ t('legacy.sign_in_again') }}</n-button>
        </div>
      </template>
    </n-modal>
  </div>
</template>

<script setup lang="ts">
import { deploymentErrorMessage } from '@/api/deploymentError';
import { reactive, ref } from 'vue';
import { useRouter } from 'vue-router';
import { useMessage } from 'naive-ui';
import AnalyticsOutline from '@vicons/ionicons5/es/AnalyticsOutline';
import ArrowForwardOutline from '@vicons/ionicons5/es/ArrowForwardOutline';
import BusinessOutline from '@vicons/ionicons5/es/BusinessOutline';
import ChevronForwardOutline from '@vicons/ionicons5/es/ChevronForwardOutline';
import LayersOutline from '@vicons/ionicons5/es/LayersOutline';
import LockClosedOutline from '@vicons/ionicons5/es/LockClosedOutline';
import PersonOutline from '@vicons/ionicons5/es/PersonOutline';
import ShieldCheckmarkOutline from '@vicons/ionicons5/es/ShieldCheckmarkOutline';
import { login, selectTenantLogin, type TenantCandidate } from '@/api/auth';
import { useAuthStore } from '@/stores/auth';
import { t } from '@/composables/i18n';
import movoLogo from '@/assets/images/movo-logo.png';

const router = useRouter();
const message = useMessage();
const authStore = useAuthStore();
const loading = ref(false);
const tenantModalVisible = ref(false);
const selectingTenant = ref(false);
const selectingMainId = ref('');
const challengeToken = ref('');
const tenantCandidates = ref<TenantCandidate[]>([]);
const form = reactive({
  username: '',
  password: '',
});

function orgInitial(candidate: TenantCandidate): string {
  const name = String(candidate.orgName || '').trim();
  return name ? Array.from(name)[0].toUpperCase() : '·';
}

async function handleLogin() {
  loading.value = true;
  try {
    const result = await login(form);
    if ('requiresTenantSelection' in result && result.requiresTenantSelection) {
      challengeToken.value = result.challengeToken;
      tenantCandidates.value = result.candidates || [];
      tenantModalVisible.value = true;
      return;
    }
    authStore.login(result);
    message.success(t('legacy.logged_in_successfully'));
    router.push('/dashboard');
  } catch (error) {
    console.error(error);
    message.error(deploymentErrorMessage(error, t('legacy.login_failed_please_check_username_password_or_if_the')));
  } finally {
    loading.value = false;
  }
}

async function handleTenantSelect(candidate: TenantCandidate) {
  if (!challengeToken.value) return;
  selectingTenant.value = true;
  selectingMainId.value = candidate.mainId;
  try {
    const result = await selectTenantLogin({
      challengeToken: challengeToken.value,
      mainId: candidate.mainId,
    });
    authStore.login(result);
    message.success(t('legacy.entered', { org: candidate.orgName || t('legacy.organization') }));
    router.push('/dashboard');
  } catch (error) {
    console.error(error);
    message.error(deploymentErrorMessage(error, t('legacy.failed_to_enter_organization_please_sign_in_again')));
    resetTenantSelection();
  } finally {
    selectingTenant.value = false;
    selectingMainId.value = '';
  }
}

async function resetTenantSelection() {
  tenantModalVisible.value = false;
  challengeToken.value = '';
  tenantCandidates.value = [];
  selectingMainId.value = '';
}
</script>

<style scoped>
.login-page {
  --lp-text: #0f1c3f;
  --lp-muted: #5c6b8a;
  --lp-line: rgba(70, 100, 170, 0.14);
  --lp-input-bg: #f4f7ff;
  --lp-input-focus: #ffffff;
  --lp-placeholder: #93a3c2;
  --lp-card-bg: rgba(255, 255, 255, 0.94);
  --lp-card-border: rgba(255, 255, 255, 0.75);
  --lp-hero-bg:
    radial-gradient(560px 320px at 88% 0%, rgba(130, 170, 255, 0.5), transparent 65%),
    radial-gradient(460px 340px at 0% 100%, rgba(80, 210, 255, 0.26), transparent 60%),
    linear-gradient(155deg, #0b1c44 0%, #143274 46%, #1d4fc4 100%);
  position: relative;
  display: grid;
  place-items: center;
  min-height: 100vh;
  padding: clamp(20px, 4vw, 48px);
  overflow-x: hidden;
  color: var(--lp-text);
  background:
    radial-gradient(1100px 700px at 12% -10%, rgba(54, 106, 255, 0.22), transparent 60%),
    radial-gradient(900px 600px at 100% 110%, rgba(78, 205, 255, 0.18), transparent 55%),
    linear-gradient(150deg, #f6f9ff 0%, #e9f0ff 55%, #e2ebff 100%);
}

html.dark .login-page {
  --lp-text: #edf3ff;
  --lp-muted: #9fb0d0;
  --lp-line: rgba(120, 150, 220, 0.2);
  --lp-input-bg: rgba(30, 42, 68, 0.72);
  --lp-input-focus: rgba(34, 48, 80, 0.95);
  --lp-placeholder: #6f82a6;
  --lp-card-bg: rgba(18, 26, 44, 0.92);
  --lp-card-border: rgba(120, 150, 220, 0.18);
  background:
    radial-gradient(1000px 640px at 15% -10%, rgba(54, 106, 255, 0.28), transparent 60%),
    radial-gradient(800px 520px at 100% 110%, rgba(38, 120, 255, 0.18), transparent 55%),
    linear-gradient(150deg, #090f1e 0%, #0d1528 60%, #0b1220 100%);
}

.login-backdrop {
  position: absolute;
  inset: 0;
  overflow: hidden;
  pointer-events: none;
}

.login-grid {
  position: absolute;
  inset: 0;
  opacity: 0.7;
  background-image:
    linear-gradient(rgba(90, 124, 210, 0.1) 1px, transparent 1px),
    linear-gradient(90deg, rgba(90, 124, 210, 0.1) 1px, transparent 1px);
  background-size: 56px 56px;
  -webkit-mask-image: radial-gradient(circle at 50% 45%, #000 0%, transparent 72%);
  mask-image: radial-gradient(circle at 50% 45%, #000 0%, transparent 72%);
}

html.dark .login-grid {
  background-image:
    linear-gradient(rgba(120, 150, 220, 0.09) 1px, transparent 1px),
    linear-gradient(90deg, rgba(120, 150, 220, 0.09) 1px, transparent 1px);
}

.login-orb {
  position: absolute;
  border-radius: 999px;
  filter: blur(80px);
  opacity: 0.55;
}

.login-orb--one {
  top: -140px;
  left: -100px;
  width: 440px;
  height: 440px;
  background: rgba(54, 106, 255, 0.4);
  animation: login-drift 16s ease-in-out infinite;
}

.login-orb--two {
  right: -140px;
  bottom: -120px;
  width: 400px;
  height: 400px;
  background: rgba(66, 190, 255, 0.32);
  animation: login-drift 20s ease-in-out infinite reverse;
}

.login-orb--three {
  top: 30%;
  right: 32%;
  width: 280px;
  height: 280px;
  background: rgba(123, 92, 255, 0.22);
  animation: login-drift 24s ease-in-out infinite;
}

.login-shell {
  position: relative;
  z-index: 1;
  display: grid;
  grid-template-columns: minmax(0, 1.08fr) minmax(360px, 430px);
  width: min(1120px, 100%);
  overflow: hidden;
  border: 1px solid var(--lp-card-border);
  border-radius: 32px;
  background: var(--lp-card-bg);
  box-shadow:
    0 40px 100px -32px rgba(12, 40, 110, 0.48),
    0 8px 24px -12px rgba(12, 40, 110, 0.16);
  backdrop-filter: blur(18px);
  animation: login-rise 0.55s cubic-bezier(0.22, 1, 0.36, 1) both;
}

html.dark .login-shell {
  box-shadow:
    0 40px 100px -32px rgba(0, 0, 0, 0.8),
    0 8px 24px -12px rgba(0, 0, 0, 0.5);
}

.login-hero {
  position: relative;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 36px;
  padding: clamp(28px, 4vw, 52px);
  overflow: hidden;
  color: #f2f7ff;
  background: var(--lp-hero-bg);
}

.login-hero::before {
  content: '';
  position: absolute;
  right: -110px;
  bottom: -130px;
  width: 340px;
  height: 340px;
  border: 1px solid rgba(255, 255, 255, 0.16);
  border-radius: 50%;
  box-shadow:
    0 0 0 44px rgba(255, 255, 255, 0.045),
    0 0 0 90px rgba(255, 255, 255, 0.03);
  pointer-events: none;
}

.login-hero::after {
  content: '';
  position: absolute;
  top: -80px;
  right: -60px;
  width: 240px;
  height: 240px;
  border-radius: 50%;
  background: radial-gradient(circle, rgba(255, 255, 255, 0.2), transparent 68%);
  pointer-events: none;
}

.hero-top {
  position: relative;
  z-index: 1;
  display: flex;
  align-items: center;
  gap: 14px;
}

.hero-logo {
  display: grid;
  place-items: center;
  width: 58px;
  height: 58px;
  padding: 7px;
  border-radius: 18px;
  background: #ffffff;
  box-shadow: 0 14px 30px rgba(0, 0, 0, 0.22);
}

.hero-logo img {
  display: block;
  width: 100%;
  height: 100%;
  object-fit: contain;
}

html.dark .hero-logo {
  background: #ffffff;
}

.hero-eyebrow {
  display: inline-flex;
  align-items: center;
  padding: 6px 12px;
  border: 1px solid rgba(255, 255, 255, 0.2);
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.12);
  color: #dfe9ff;
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  backdrop-filter: blur(8px);
}

.hero-body {
  position: relative;
  z-index: 1;
}

.hero-body h1 {
  margin: 0 0 14px;
  font-size: clamp(30px, 3.4vw, 44px);
  font-weight: 800;
  line-height: 1.15;
  letter-spacing: -0.02em;
}

.hero-desc {
  margin: 0;
  max-width: 34em;
  color: rgba(235, 244, 255, 0.78);
  font-size: 15px;
  line-height: 1.75;
}

.hero-points {
  display: grid;
  gap: 12px;
  margin: 32px 0 0;
  padding: 0;
  list-style: none;
}

.hero-points li {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  padding: 12px 14px;
  border: 1px solid rgba(255, 255, 255, 0.12);
  border-radius: 16px;
  background: rgba(255, 255, 255, 0.07);
  backdrop-filter: blur(6px);
}

.point-icon {
  display: grid;
  place-items: center;
  flex: 0 0 auto;
  width: 34px;
  height: 34px;
  border-radius: 10px;
  background: rgba(255, 255, 255, 0.14);
  color: #dbe8ff;
}

.point-copy {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.point-copy strong {
  color: #f5f9ff;
  font-size: 14px;
  font-weight: 700;
}

.point-copy small {
  color: rgba(226, 238, 255, 0.68);
  font-size: 12.5px;
  line-height: 1.5;
}

.hero-foot {
  position: relative;
  z-index: 1;
  display: flex;
  align-items: center;
  gap: 8px;
  color: rgba(220, 233, 255, 0.62);
  font-size: 12px;
}

.hero-status-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #5ee6a8;
  box-shadow: 0 0 0 4px rgba(94, 230, 168, 0.18);
}

.login-card {
  display: flex;
  flex-direction: column;
  justify-content: center;
  gap: 26px;
  padding: clamp(28px, 3.6vw, 46px);
  background: transparent;
}

.card-head {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
}

.card-badge {
  display: grid;
  place-items: center;
  width: 46px;
  height: 46px;
  margin-bottom: 18px;
  border-radius: 14px;
  background: linear-gradient(135deg, #366aff, #7aa2ff);
  color: #ffffff;
  box-shadow: 0 12px 24px -10px rgba(54, 106, 255, 0.7);
}

.card-head h2 {
  margin: 0;
  color: var(--lp-text);
  font-size: 26px;
  font-weight: 800;
  letter-spacing: -0.01em;
}

.card-head p {
  margin: 8px 0 0;
  color: var(--lp-muted);
  font-size: 13.5px;
  line-height: 1.6;
}

.login-form :deep(.n-form-item) {
  margin-bottom: 18px;
}

.login-form :deep(.n-form-item:last-of-type) {
  margin-bottom: 22px;
}

.login-form :deep(.n-form-item-label) {
  padding-bottom: 6px;
  color: var(--lp-muted);
  font-size: 13px;
  font-weight: 600;
}

.login-form :deep(.n-input) {
  --n-height: 48px;
  --n-border-radius: 14px;
  --n-color: var(--lp-input-bg);
  --n-color-focus: var(--lp-input-focus);
  --n-text-color: var(--lp-text);
  --n-placeholder-color: var(--lp-placeholder);
  --n-caret-color: #366aff;
  --n-border: 1px solid var(--lp-line);
  --n-border-hover: 1px solid rgba(54, 106, 255, 0.45);
  --n-border-focus: 1px solid #366aff;
  --n-box-shadow-focus: 0 0 0 3px rgba(54, 106, 255, 0.16);
  font-size: 14px;
}

.field-icon {
  color: var(--lp-muted);
}

.login-submit {
  --n-height: 48px;
  --n-border-radius: 14px;
  font-size: 15px;
  font-weight: 700;
  letter-spacing: 0.02em;
  box-shadow: 0 18px 32px -16px rgba(54, 106, 255, 0.85);
  transition: transform 0.18s ease, box-shadow 0.18s ease, filter 0.18s ease;
}

.login-submit:hover:not(.n-button--disabled) {
  transform: translateY(-1px);
  filter: brightness(1.03);
  box-shadow: 0 22px 36px -16px rgba(54, 106, 255, 0.95);
}

.login-submit:active:not(.n-button--disabled) {
  transform: translateY(0);
}

.card-foot {
  display: flex;
  align-items: center;
  gap: 8px;
  padding-top: 18px;
  border-top: 1px solid var(--lp-line);
  color: var(--lp-muted);
  font-size: 12px;
  line-height: 1.5;
}

.tenant-hint {
  margin: 0 0 16px;
  color: #64748b;
  font-size: 13px;
  line-height: 1.6;
}

html.dark .tenant-hint {
  color: #9fb0d0;
}

.tenant-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.tenant-option {
  display: flex;
  align-items: center;
  gap: 14px;
  width: 100%;
  padding: 14px 16px;
  border: 1px solid #dbe5f5;
  border-radius: 16px;
  background: #ffffff;
  cursor: pointer;
  text-align: left;
  transition: transform 0.2s ease, border-color 0.2s ease, background-color 0.2s ease, box-shadow 0.2s ease;
}

.tenant-option:hover:not(:disabled) {
  transform: translateY(-1px);
  border-color: #8fb0ff;
  background: #f7faff;
  box-shadow: 0 12px 24px -10px rgba(54, 106, 255, 0.32);
}

.tenant-option:focus-visible {
  outline: 2px solid #366aff;
  outline-offset: 2px;
}

.tenant-option:disabled {
  cursor: not-allowed;
  opacity: 0.62;
}

html.dark .tenant-option {
  border-color: #2a3a58;
  background: #141d30;
}

html.dark .tenant-option:hover:not(:disabled) {
  border-color: #4c6fd0;
  background: #19243b;
}

.tenant-avatar {
  display: grid;
  place-items: center;
  flex: 0 0 auto;
  width: 42px;
  height: 42px;
  border-radius: 12px;
  background: linear-gradient(135deg, #366aff, #7aa2ff);
  color: #ffffff;
  font-size: 16px;
  font-weight: 800;
  box-shadow: inset 0 0 0 1px rgba(255, 255, 255, 0.25);
}

.tenant-copy {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
}

.tenant-copy strong {
  overflow: hidden;
  color: #12234b;
  font-size: 15px;
  font-weight: 700;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.tenant-copy small {
  color: #6b7c9c;
  font-size: 12.5px;
}

html.dark .tenant-copy strong {
  color: #eef4ff;
}

html.dark .tenant-copy small {
  color: #9fb0d0;
}

.tenant-action {
  display: grid;
  place-items: center;
  flex: 0 0 auto;
  color: #9db1d6;
  transition: transform 0.2s ease, color 0.2s ease;
}

.tenant-option:hover:not(:disabled) .tenant-action {
  color: #366aff;
  transform: translateX(2px);
}

.tenant-empty {
  padding: 26px 12px;
  color: #6b7c9c;
  text-align: center;
}

html.dark .tenant-empty {
  color: #9fb0d0;
}

.tenant-footer {
  display: flex;
  justify-content: flex-end;
}

@keyframes login-rise {
  from {
    opacity: 0;
    transform: translateY(18px) scale(0.985);
  }
  to {
    opacity: 1;
    transform: translateY(0) scale(1);
  }
}

@keyframes login-drift {
  0%,
  100% {
    transform: translate3d(0, 0, 0) scale(1);
  }
  50% {
    transform: translate3d(16px, -22px, 0) scale(1.06);
  }
}

@media (prefers-reduced-motion: reduce) {
  .login-shell,
  .login-orb {
    animation: none;
  }
}

@media (max-width: 1000px) {
  .login-shell {
    grid-template-columns: 1fr;
    width: min(560px, 100%);
  }

  .login-hero {
    gap: 20px;
    padding: 26px 26px 22px;
  }

  .hero-points {
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 8px;
    margin-top: 22px;
  }

  .hero-points li {
    flex-direction: column;
    padding: 12px;
  }

  .hero-foot {
    display: none;
  }
}

@media (max-width: 640px) {
  .login-page {
    padding: 14px;
  }

  .login-shell {
    border-radius: 24px;
  }

  .login-hero {
    padding: 22px 20px;
  }

  .hero-body h1 {
    font-size: 24px;
  }

  .hero-desc {
    font-size: 13.5px;
  }

  .hero-points {
    display: none;
  }

  .login-card {
    padding: 24px 20px 26px;
  }

  .card-head h2 {
    font-size: 22px;
  }
}
</style>
