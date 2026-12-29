<template>
  <div class="mail-settings" :class="{ 'is-embedded': embedded }">
    <header v-if="!embedded" class="panel-header">
      <div>
        <div class="panel-title">邮件服务 (SMTP)</div>
        <div class="panel-subtitle">配置内网邮件服务器用于发送“找回密码”邮箱验证码。支持 IP 白名单免密中继与自签证书。</div>
      </div>
      <n-button type="primary" :loading="saving" :disabled="loading" @click="save">保存配置</n-button>
    </header>

    <n-spin :class="{ 'admin-settings-state': loading }" :show="loading">
      <section class="settings-section">
        <n-space justify="space-between" align="center">
          <div class="section-title">启用邮箱验证码找回密码</div>
          <n-switch v-model:value="form.enabled" />
        </n-space>
        <div class="section-help">
          开启后，登录页“找回密码”默认使用邮箱验证码（用户仍可通过密保问题找回）；未开启时保持现有密保找回。
        </div>
      </section>

      <section class="settings-section">
        <div class="section-title">SMTP 服务器连接</div>
        <div class="section-help">
          内网中继提示：若邮件服务器按 IP 白名单放行，发件账号与密码同时留空即可；纯明文 25 端口请选择“无加密”。
        </div>
        <n-form label-placement="top" :show-feedback="false" class="mail-form">
          <n-grid :cols="24" :x-gap="16" :y-gap="4" responsive="screen" item-responsive>
            <n-grid-item span="24 m:16">
              <n-form-item label="SMTP 服务器地址" required>
                <n-input v-model:value="form.host" placeholder="例如 192.168.1.20 或 mail.corp.local" maxlength="200" />
              </n-form-item>
            </n-grid-item>
            <n-grid-item span="24 m:8">
              <n-form-item label="端口" required>
                <n-input-number v-model:value="form.port" :min="1" :max="65535" style="width: 100%" placeholder="25" />
              </n-form-item>
            </n-grid-item>
            <n-grid-item span="24 m:12">
              <n-form-item label="加密方式" required>
                <n-select v-model:value="form.security" :options="securityOptions" @update:value="onSecurityChange" />
              </n-form-item>
            </n-grid-item>
            <n-grid-item span="24 m:12" v-if="form.security !== 'none'">
              <n-form-item label="证书校验（内网自签证书可关闭）">
                <n-space align="center" style="height: 34px">
                  <n-switch v-model:value="form.verifyTls" />
                  <span class="field-help">{{ form.verifyTls ? '严格校验证书' : '跳过证书校验（推荐内网自签环境）' }}</span>
                </n-space>
              </n-form-item>
            </n-grid-item>
          </n-grid>

          <n-grid :cols="24" :x-gap="16" :y-gap="4" responsive="screen" item-responsive class="mt-block">
            <n-grid-item span="24 m:12">
              <n-form-item label="发件账号（免密中继可留空）">
                <n-input v-model:value="form.username" placeholder="如 notify@corp.local，免密时留空" maxlength="200" autocomplete="off" />
              </n-form-item>
            </n-grid-item>
            <n-grid-item span="24 m:12">
              <n-form-item label="发件密码 / 授权码（免密中继可留空）">
                <div class="password-field">
                  <n-input
                    v-model:value="form.password"
                    type="password"
                    show-password-on="click"
                    :placeholder="passwordPlaceholder"
                    maxlength="512"
                    autocomplete="new-password"
                  />
                  <n-button
                    v-if="passwordConfigured && !form.clearPassword"
                    size="small"
                    quaternary
                    type="error"
                    @click="clearSavedPassword"
                  >清除密码</n-button>
                </div>
              </n-form-item>
            </n-grid-item>
          </n-grid>
        </n-form>
      </section>

      <section class="settings-section">
        <div class="section-title">发件人信息</div>
        <div class="section-help">发件人邮箱需是 SMTP 服务器允许发送的地址（很多内网服务器会拒绝未授权的 From 地址）。</div>
        <n-form label-placement="top" :show-feedback="false" class="mail-form">
          <n-grid :cols="24" :x-gap="16" :y-gap="4" responsive="screen" item-responsive>
            <n-grid-item span="24 m:12">
              <n-form-item label="发件人邮箱" required>
                <n-input v-model:value="form.fromEmail" placeholder="例如 noreply@corp.local" maxlength="128" />
              </n-form-item>
            </n-grid-item>
            <n-grid-item span="24 m:12">
              <n-form-item label="发件人名称（显示名）">
                <n-input v-model:value="form.fromName" placeholder="例如 密码找回服务" maxlength="100" />
              </n-form-item>
            </n-grid-item>
            <n-grid-item span="24 m:12">
              <n-form-item label="验证码有效期（分钟）">
                <n-input-number
                  :value="Math.round(form.codeTtlSeconds / 60)"
                  :min="2"
                  :max="60"
                  style="width: 100%"
                  @update:value="onTtlMinutesChange"
                />
              </n-form-item>
            </n-grid-item>
          </n-grid>
        </n-form>
      </section>

      <section class="settings-section">
        <div class="section-title">发送测试邮件</div>
        <div class="section-help">使用上方当前填写的参数立即发送一封测试邮件（无需先保存），验证内网邮件服务器是否可达。</div>
        <div class="test-row">
          <n-input v-model:value="testEmail" placeholder="输入接收测试邮件的邮箱地址" maxlength="128" class="test-input" />
          <n-button type="primary" secondary :loading="testing" @click="sendTest">发送测试邮件</n-button>
        </div>
        <n-alert
          v-if="testResult"
          :type="testResult.ok ? 'success' : 'error'"
          :title="testResult.ok ? '测试发送成功' : `测试发送失败（阶段：${stageLabel(testResult.stage)}）`"
          :bordered="false"
          class="test-alert"
        >
          {{ testResult.message }}
        </n-alert>
      </section>
    </n-spin>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue';
import axios from 'axios';
import { useMessage } from 'naive-ui';
import {
  fetchMailSettings,
  saveMailSettings,
  testMailSettings,
  type MailSettingsPayload,
  type MailSecurityMode,
  type MailTestResult,
} from '@/api/mail-settings';

const message = useMessage();
withDefaults(defineProps<{ embedded?: boolean }>(), { embedded: false });
const emit = defineEmits<{ saved: [] }>();
const loading = ref(false);
const saving = ref(false);
const testing = ref(false);
const passwordConfigured = ref(false);
const testEmail = ref('');
const testResult = ref<MailTestResult | null>(null);

const form = reactive({
  enabled: false,
  host: '',
  port: 25,
  security: 'none' as MailSecurityMode,
  verifyTls: false,
  username: '',
  password: '',
  clearPassword: false,
  fromEmail: '',
  fromName: '',
  codeTtlSeconds: 600,
});

const securityOptions = [
  { label: '无加密（内网 25 端口常用）', value: 'none' },
  { label: 'SSL / SMTPS（465 端口）', value: 'ssl' },
  { label: 'STARTTLS（587 端口）', value: 'starttls' },
];

const passwordPlaceholder = computed(() => {
  if (form.clearPassword) return '已标记清除密码（保存后生效）';
  return passwordConfigured.value ? '已配置密码，留空则不修改' : '选填，内网免密中继可留空';
});

function onSecurityChange(mode: MailSecurityMode) {
  if (mode === 'ssl' && (form.port === 25 || form.port === 587)) form.port = 465;
  else if (mode === 'starttls' && (form.port === 25 || form.port === 465)) form.port = 587;
  else if (mode === 'none' && (form.port === 465 || form.port === 587)) form.port = 25;
}

function onTtlMinutesChange(minutes: number | null) {
  const value = Math.min(60, Math.max(2, Number(minutes || 10)));
  form.codeTtlSeconds = value * 60;
}

function clearSavedPassword() {
  form.clearPassword = true;
  form.password = '';
  form.username = '';
}

function buildPayload(): MailSettingsPayload {
  return { ...form };
}

function errorText(error: unknown): string {
  if (axios.isAxiosError(error)) {
    const detail = error.response?.data?.detail;
    if (typeof detail === 'string' && detail) return detail;
    return error.message || '请求失败';
  }
  return error instanceof Error ? error.message : String(error || '请求失败');
}

function applySettings(settings: Awaited<ReturnType<typeof fetchMailSettings>>) {
  form.enabled = settings.enabled;
  form.host = settings.host;
  form.port = settings.port;
  form.security = settings.security;
  form.verifyTls = settings.verifyTls;
  form.username = settings.username;
  form.password = '';
  form.clearPassword = false;
  form.fromEmail = settings.fromEmail;
  form.fromName = settings.fromName;
  form.codeTtlSeconds = settings.codeTtlSeconds;
  passwordConfigured.value = settings.passwordConfigured;
}

async function load() {
  loading.value = true;
  try {
    applySettings(await fetchMailSettings());
  } catch (error) {
    message.error(errorText(error));
  } finally {
    loading.value = false;
  }
}

async function save() {
  if (form.enabled && (!form.host.trim() || !form.fromEmail.trim())) {
    message.error('启用前请填写 SMTP 服务器地址和发件人邮箱');
    return;
  }
  saving.value = true;
  try {
    applySettings(await saveMailSettings(buildPayload()));
    message.success('邮件服务配置已保存');
    emit('saved');
  } catch (error) {
    message.error(errorText(error));
  } finally {
    saving.value = false;
  }
}

function stageLabel(stage: string): string {
  const map: Record<string, string> = {
    config: '参数配置',
    connect: '服务器连接',
    tls: 'SSL/TLS 加密握手',
    login: '账号认证',
    send: '邮件投递',
  };
  return map[stage] || stage;
}

async function sendTest() {
  const toEmail = testEmail.value.trim();
  if (!toEmail) {
    message.warning('请先填写测试收件邮箱');
    return;
  }
  if (!form.host.trim() || !form.fromEmail.trim()) {
    message.warning('请先填写 SMTP 服务器地址和发件人邮箱');
    return;
  }
  testing.value = true;
  testResult.value = null;
  try {
    testResult.value = await testMailSettings(toEmail, buildPayload());
    if (testResult.value.ok) message.success('测试邮件已发出');
  } catch (error) {
    testResult.value = { ok: false, stage: 'config', message: errorText(error) };
  } finally {
    testing.value = false;
  }
}

onMounted(load);

defineExpose({ save, saving });
</script>

<style scoped>
.mail-settings {
  width: 100%;
  min-width: 0;
}

.mail-settings.is-embedded :deep(.n-form) {
  max-width: none;
}

.panel-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 20px;
  padding-bottom: 18px;
  border-bottom: 1px solid #eef1f6;
}

.panel-title {
  color: #172033;
  font-size: 22px;
  font-weight: 700;
}

.panel-subtitle,
.section-help,
.field-help {
  color: #667085;
  font-size: 13px;
  line-height: 1.6;
}

.panel-subtitle {
  margin-top: 4px;
}

.settings-section {
  padding: 24px 0;
  border-bottom: 1px solid #eef1f6;
}

.section-title {
  color: #172033;
  font-size: 16px;
  font-weight: 700;
}

.section-help {
  margin: 5px 0 16px;
}

.mail-form {
  max-width: 860px;
}

.mail-form :deep(.n-form-item) {
  margin-bottom: 18px;
}

.mail-form :deep(.n-form-item:last-child) {
  margin-bottom: 4px;
}

.mt-block {
  margin-top: 4px;
}

.password-field {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
}

.test-row {
  display: flex;
  align-items: center;
  gap: 12px;
  max-width: 560px;
}

.test-input {
  flex: 1;
  min-width: 0;
}

.test-alert {
  margin-top: 14px;
  max-width: 720px;
}

:global(html.dark) .panel-title,
:global(html.dark) .section-title {
  color: #f4f4f5;
}

:global(html.dark) .panel-header,
:global(html.dark) .settings-section {
  border-color: #263044;
}

@media (max-width: 760px) {
  .panel-header {
    flex-direction: column;
  }
  .test-row {
    flex-direction: column;
    align-items: stretch;
  }
}
</style>