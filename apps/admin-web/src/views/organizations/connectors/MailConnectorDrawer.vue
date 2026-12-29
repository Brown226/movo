<template>
  <n-drawer :show="show" :width="680" placement="right" @update:show="emit('update:show', $event)">
    <n-drawer-content title="邮件服务 (SMTP)" closable>
      <div v-if="show" class="mail-drawer-body">
        <div class="provider-banner">
          <ProviderIcon provider="smtp" />
          <div>
            <div class="provider-banner-name">邮件服务 (SMTP)</div>
            <div class="provider-banner-desc">
              用于发送“找回密码”邮箱验证码。内网按 IP 白名单放行时，发件账号与密码同时留空即可。
            </div>
          </div>
        </div>
        <MailSettingsPanel ref="panelRef" embedded @saved="onSaved" />
      </div>

      <template #footer>
        <n-space justify="end">
          <n-button @click="emit('update:show', false)">{{ t('legacy.cancel') }}</n-button>
          <n-button type="primary" :loading="savingFromPanel" @click="submit">
            {{ t('connectors.actions.save') }}
          </n-button>
        </n-space>
      </template>
    </n-drawer-content>
  </n-drawer>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';
import { NButton, NDrawer, NDrawerContent, NSpace } from 'naive-ui';
import MailSettingsPanel from '@/components/settings/MailSettingsPanel.vue';
import { t } from '@/composables/i18n';
import ProviderIcon from './ProviderIcon.vue';

defineProps<{ show: boolean }>();
const emit = defineEmits<{
  'update:show': [value: boolean];
  saved: [];
}>();

const panelRef = ref<InstanceType<typeof MailSettingsPanel> | null>(null);
const savingFromPanel = computed(() => Boolean(panelRef.value?.saving));

function submit() {
  void panelRef.value?.save();
}

function onSaved() {
  emit('update:show', false);
  emit('saved');
}
</script>

<style scoped>
.provider-banner {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 14px 16px;
  margin-bottom: 18px;
  border: 1px solid #e6ebf5;
  border-radius: 10px;
  background: #f8faff;
}
.provider-banner-name {
  font-size: 14px;
  font-weight: 700;
  color: #17233d;
}
.provider-banner-desc {
  margin-top: 4px;
  font-size: 12px;
  line-height: 1.55;
  color: #64748b;
}
.mail-drawer-body :deep(.settings-section:first-of-type) {
  padding-top: 0;
}
</style>