<script setup lang="ts">
import { computed } from 'vue';
import { t } from '@/composables/i18n';

defineProps<{
  items: { label: string; opens: number; users: number }[];
  emptyText?: string;
}>();

const maxOpens = (items: { opens: number }[]) => Math.max(1, ...items.map(i => i.opens));
</script>

<template>
  <div v-if="!items.length" class="bar-empty">{{ emptyText || t('portalAnalytics.noData') }}</div>
  <div v-else class="bar-list">
    <div v-for="item in items" :key="item.label" class="bar-item">
      <div class="bar-head">
        <span class="bar-label" :title="item.label">{{ item.label }}</span>
        <span class="bar-val">{{ t('portalAnalytics.opensUsersLabel', { opens: item.opens, users: item.users }) }}</span>
      </div>
      <div class="bar-track">
        <div class="bar-fill" :style="{ width: `${(item.opens / maxOpens(items)) * 100}%` }" />
      </div>
    </div>
  </div>
</template>

<style scoped>
.bar-list { display: flex; flex-direction: column; gap: 12px; }
.bar-item { display: flex; flex-direction: column; gap: 5px; }
.bar-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; font-size: 12px; }
.bar-label { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; color: #334155; font-weight: 600; min-width: 0; }
.bar-val { color: #64748b; flex-shrink: 0; font-size: 11px; }
.bar-track { height: 8px; width: 100%; border-radius: 999px; background: #f1f5f9; overflow: hidden; }
.bar-fill { height: 100%; border-radius: 999px; background: #3b82f6; transition: width 0.3s ease; }
.bar-empty { padding: 20px 0; text-align: center; font-size: 12px; color: #94a3b8; }
</style>
