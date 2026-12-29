<template>
  <!-- 未配置：与 ConnectorPlatformCard 同风格的虚线平台卡 -->
  <article
    v-if="!settings || !settings.configured"
    class="smtp-platform-card"
    tabindex="0"
    role="button"
    @click="emit('configure')"
    @keydown.enter.prevent="emit('configure')"
  >
    <div class="card-head">
      <div class="card-identity">
        <ProviderIcon provider="smtp" />
        <div class="card-id-text">
          <div class="card-title-row">
            <span class="card-name">邮件服务 (SMTP)</span>
            <n-tag size="small" :bordered="false" class="status-unconfigured">未配置</n-tag>
          </div>
          <span class="card-sub">邮件发送渠道 · smtp</span>
        </div>
      </div>
    </div>

    <p class="card-desc">配置内网 SMTP 邮件服务器，用于发送“找回密码”的邮箱验证码。支持 IP 白名单免密中继与自签证书。</p>

    <div class="cap-pills">
      <n-tag size="small" :bordered="false" type="info">密码找回验证码</n-tag>
      <n-tag size="small" :bordered="false" type="info">内网免密中继</n-tag>
    </div>

    <div class="card-footer">
      <n-button type="primary" size="small" strong @click.stop="emit('configure')">
        {{ t('connectors.actions.setupNow') }}
      </n-button>
    </div>
  </article>

  <!-- 已配置：与 ConnectorInstanceCard 同风格的实例卡 -->
  <article
    v-else
    class="smtp-instance-card"
    :class="{ 'instance-card-disabled': !settings.enabled }"
    tabindex="0"
    role="button"
    @click="emit('configure')"
    @keydown.enter.prevent="emit('configure')"
  >
    <div class="card-head">
      <div class="card-identity">
        <ProviderIcon provider="smtp" />
        <div class="card-id-text">
          <div class="card-title-row">
            <span class="card-name">邮件服务 (SMTP)</span>
            <n-tag size="small" :bordered="false" :type="settings.enabled ? 'success' : 'default'">
              {{ settings.enabled ? t('connectors.status.enabled') : t('connectors.status.disabled') }}
            </n-tag>
          </div>
          <span class="card-sub">{{ settings.host }}:{{ settings.port }}</span>
        </div>
      </div>
    </div>

    <div class="cap-pills">
      <n-tag size="small" type="info" :bordered="false">密码找回验证码</n-tag>
      <n-tag size="small" type="success" :bordered="false">{{ securityLabel }}</n-tag>
    </div>

    <div class="sync-status-line">
      <span>发件邮箱：{{ settings.fromEmail }}</span>
    </div>

    <div class="card-actions" @click.stop>
      <n-space :size="8">
        <n-button size="small" type="primary" secondary @click="emit('configure')">
          {{ t('connectors.actions.configure') }}
        </n-button>
      </n-space>
    </div>
  </article>
</template>

<script setup lang="ts">
import { computed } from 'vue';
import { NButton, NSpace, NTag } from 'naive-ui';
import type { MailSettings } from '@/api/mail-settings';
import { t } from '@/composables/i18n';
import ProviderIcon from './ProviderIcon.vue';

const props = defineProps<{ settings: MailSettings | null }>();
const emit = defineEmits<{ configure: [] }>();

const securityLabel = computed(() => {
  const mode = props.settings?.security;
  if (mode === 'ssl') return 'SSL 加密';
  if (mode === 'starttls') return 'STARTTLS';
  return '内网直连 / 明文';
});
</script>

<style scoped>
.smtp-instance-card {
  min-height: 210px;
  padding: 16px;
  border: 1px solid rgba(28, 45, 82, 0.09);
  border-radius: 10px;
  background: #fff;
  box-shadow: 0 6px 16px rgba(15, 31, 69, 0.05), 0 1px 2px rgba(15, 31, 69, 0.03);
  display: flex;
  flex-direction: column;
  cursor: pointer;
  transition: border-color 0.2s, box-shadow 0.2s, transform 0.2s;
}
.smtp-instance-card:hover {
  border-color: rgba(45, 99, 255, 0.4);
  box-shadow: 0 12px 28px rgba(33, 58, 126, 0.12), 0 3px 8px rgba(33, 58, 126, 0.06);
  transform: translateY(-2px);
}
.instance-card-disabled {
  background: linear-gradient(180deg, #fbfcfe, #f6f8fc);
}

.smtp-platform-card {
  min-height: 210px;
  padding: 16px;
  border: 1px dashed #cfd9ea;
  border-radius: 10px;
  background: linear-gradient(180deg, #fcfdff, #f8faff);
  display: flex;
  flex-direction: column;
  cursor: pointer;
  transition: border-color 0.2s, box-shadow 0.2s, transform 0.2s, background 0.2s;
}
.smtp-platform-card:hover {
  border-style: solid;
  border-color: rgba(45, 99, 255, 0.45);
  background: #fff;
  box-shadow: 0 12px 28px rgba(33, 58, 126, 0.1), 0 3px 8px rgba(33, 58, 126, 0.05);
  transform: translateY(-2px);
}

.card-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
}
.card-identity {
  display: flex;
  gap: 12px;
  align-items: center;
  min-width: 0;
}
.card-id-text {
  min-width: 0;
}
.card-title-row {
  display: flex;
  align-items: center;
  gap: 8px;
}
.card-name {
  font-size: 15px;
  font-weight: 700;
  color: #17233d;
}
.card-sub {
  display: block;
  margin-top: 2px;
  font-size: 12px;
  color: #64748b;
  word-break: break-all;
}
.status-unconfigured {
  background: #eef2f8;
  color: #606f8a;
}
.card-desc {
  margin: 12px 0 0;
  font-size: 13px;
  line-height: 1.55;
  color: #5f6f85;
  display: -webkit-box;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
  overflow: hidden;
}
.cap-pills {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 12px;
}
.sync-status-line {
  margin-top: 10px;
  font-size: 12px;
  color: #475569;
}
.card-actions {
  margin-top: auto;
  padding-top: 14px;
  border-top: 1px solid #edf1f7;
  display: flex;
  align-items: center;
}
.card-footer {
  margin-top: auto;
  padding-top: 14px;
  display: flex;
  justify-content: flex-end;
  gap: 8px;
}
</style>