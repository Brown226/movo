<script setup lang="ts">
import { NCard, NTag, NEmpty } from 'naive-ui';
import { t } from '@/composables/i18n';
import type { AnalyticsOverview } from '@/api/appPortalAnalytics';
import { formatDateTime } from './format';

defineProps<{ health: AnalyticsOverview['health'] }>();
</script>

<template>
  <div class="health-grid">
    <n-card :title="t('portalAnalytics.zeroClickTitle')" size="small" :bordered="true" class="panel-card">
      <n-empty v-if="!health.zeroClickApps.length" size="small" :description="t('portalAnalytics.noData')" />
      <ul v-else class="health-list">
        <li v-for="item in health.zeroClickApps" :key="item.appId" class="health-item">
          <div class="health-text">
            <div class="health-title">{{ item.name }}</div>
            <div class="health-sub">{{ item.categoryName }}</div>
          </div>
          <n-tag size="tiny" type="warning" :bordered="false">{{ t('portalAnalytics.statusActive') }}</n-tag>
        </li>
      </ul>
    </n-card>

    <n-card :title="t('portalAnalytics.loadErrorTitle')" size="small" :bordered="true" class="panel-card">
      <n-empty v-if="!health.loadErrors.length" size="small" :description="t('portalAnalytics.noData')" />
      <ul v-else class="health-list">
        <li v-for="(item, idx) in health.loadErrors" :key="`${item.appId}-${idx}`" class="health-item-col">
          <div class="health-item-row">
            <span class="health-title">{{ item.appName }}</span>
            <n-tag size="tiny" type="error" :bordered="false">{{ t('portalAnalytics.loadErrorType') }}</n-tag>
          </div>
          <div class="health-sub health-sub-gap">{{ item.userName || item.deptName || '—' }} · {{ formatDateTime(item.occurredAt) }}</div>
        </li>
      </ul>
    </n-card>

    <n-card :title="t('portalAnalytics.jumpOutTitle')" size="small" :bordered="true" class="panel-card">
      <n-empty v-if="!health.jumpOutTop.length" size="small" :description="t('portalAnalytics.noData')" />
      <ul v-else class="health-list">
        <li v-for="item in health.jumpOutTop" :key="item.appId" class="health-item">
          <div class="health-text">
            <div class="health-title">{{ item.appName }}</div>
          </div>
          <span class="jump-val">
            {{ item.jumpOutCount }}<span v-if="item.jumpOutRate !== null" class="jump-rate">（{{ item.jumpOutRate }}%）</span>
          </span>
        </li>
      </ul>
    </n-card>
  </div>
</template>

<style scoped>
.health-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px; }
.panel-card { border-radius: 12px; }
.health-list { list-style: none; padding: 0; margin: 0; max-height: 230px; overflow-y: auto; display: flex; flex-direction: column; gap: 10px; }
.health-item { display: flex; align-items: center; justify-content: space-between; gap: 10px; font-size: 12px; padding-bottom: 8px; border-bottom: 1px solid #f1f5f9; }
.health-item:last-child { border-bottom: 0; padding-bottom: 0; }
.health-item-col { font-size: 12px; padding-bottom: 8px; border-bottom: 1px solid #f1f5f9; }
.health-item-col:last-child { border-bottom: 0; padding-bottom: 0; }
.health-item-row { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
.health-text { min-width: 0; flex: 1; }
.health-title { font-weight: 600; color: #1e293b; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.health-sub { color: #64748b; font-size: 11px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.health-sub-gap { margin-top: 3px; }
.jump-val { color: #475569; flex-shrink: 0; font-weight: 600; }
.jump-rate { margin-left: 4px; color: #94a3b8; font-weight: 400; }

@media (max-width: 1280px) {
  .health-grid { grid-template-columns: 1fr; }
}
</style>
