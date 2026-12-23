<script setup lang="ts">
import { NDrawer, NDrawerContent, NSpin, NCard, NTable, NTag } from 'naive-ui';
import { t } from '@/composables/i18n';
import type { AnalyticsAppDetail } from '@/api/appPortalAnalytics';
import TrendLineChart from './TrendLineChart.vue';
import HorizontalBars from './HorizontalBars.vue';
import { formatDuration, formatDateTime, formatChangePct } from './format';

defineProps<{ show: boolean; loading: boolean; detail: AnalyticsAppDetail | null }>();
const emit = defineEmits<{ 'update:show': [value: boolean] }>();
</script>

<template>
  <n-drawer
    :show="show" :width="'min(96vw, 880px)'" placement="right"
    @update:show="emit('update:show', $event)"
  >
    <n-drawer-content :title="t('portalAnalytics.detailTitle')" closable body-content-style="padding: 16px;">
      <n-spin :show="loading">
        <div v-if="detail" class="detail-body">
          <div class="detail-head">
            <h3 class="detail-name">{{ detail.app.name }}</h3>
            <n-tag size="small" :type="detail.app.status === 'active' ? 'success' : detail.app.status === 'deleted' ? 'error' : 'default'" :bordered="false">
              {{ detail.app.status === 'active' ? t('portalAnalytics.statusActive') : detail.app.status === 'deleted' ? t('portalAnalytics.statusDeleted') : t('portalAnalytics.statusDisabled') }}
            </n-tag>
            <span class="detail-cat">{{ detail.app.categoryName }}</span>
          </div>

          <div class="mini-grid">
            <div class="mini-card">
              <div class="mini-label">{{ t('portalAnalytics.kpiOpens') }}</div>
              <div class="mini-value mini-blue">{{ detail.app.opens }}</div>
              <div class="mini-note">{{ formatChangePct(detail.app.changePct) }}</div>
            </div>
            <div class="mini-card">
              <div class="mini-label">{{ t('portalAnalytics.kpiUsers') }}</div>
              <div class="mini-value">{{ detail.app.users }}</div>
            </div>
            <div class="mini-card">
              <div class="mini-label">{{ t('portalAnalytics.kpiAvgOpens') }}</div>
              <div class="mini-value">{{ detail.app.avgOpensPerUser }}</div>
            </div>
            <div class="mini-card">
              <div class="mini-label">{{ t('portalAnalytics.kpiAvgDuration') }}</div>
              <div class="mini-value mini-green">{{ formatDuration(detail.app.avgDurationSeconds) }}</div>
            </div>
          </div>

          <n-card size="small" :title="t('portalAnalytics.trendTitle')" class="panel-card section-gap">
            <TrendLineChart :points="detail.trend" />
          </n-card>

          <div class="detail-grid-2 section-gap">
            <n-card size="small" :title="t('portalAnalytics.deptBreakdown')" class="panel-card">
              <HorizontalBars :items="detail.departments.map(d => ({ label: d.deptName, opens: d.opens, users: d.users }))" />
            </n-card>
            <n-card size="small" :title="t('portalAnalytics.top10Users')" class="panel-card">
              <div class="table-scroll">
                <n-table size="small" :bordered="false">
                  <thead><tr><th>{{ t('portalAnalytics.colUser') }}</th><th>{{ t('portalAnalytics.colDept') }}</th><th>{{ t('portalAnalytics.colOpens') }}</th><th>{{ t('portalAnalytics.colTotalDuration') }}</th></tr></thead>
                  <tbody>
                    <tr v-for="(u, idx) in detail.topUsers" :key="idx">
                      <td>{{ u.userName }}</td>
                      <td>{{ u.deptName || '—' }}</td>
                      <td>{{ u.opens }}</td>
                      <td>{{ formatDuration(u.durationSeconds) }}</td>
                    </tr>
                  </tbody>
                </n-table>
              </div>
            </n-card>
          </div>

          <n-card size="small" :title="t('portalAnalytics.recent20')" class="panel-card">
            <div class="table-scroll">
              <n-table size="small" :bordered="false">
                <thead>
                  <tr><th>{{ t('portalAnalytics.colUser') }}</th><th>{{ t('portalAnalytics.colOpenMode') }}</th><th>{{ t('portalAnalytics.colTime') }}</th><th>{{ t('portalAnalytics.colDuration') }}</th></tr>
                </thead>
                <tbody>
                  <tr v-for="r in detail.recent" :key="r.id">
                    <td>{{ r.userName }}</td>
                    <td>{{ r.openMode === 'window' ? t('portalAnalytics.modeWindow') : t('portalAnalytics.modeIframe') }}</td>
                    <td class="nowrap">{{ formatDateTime(r.startedAt) }}</td>
                    <td>{{ r.openMode === 'window' ? '—' : formatDuration(r.activeSeconds) }}</td>
                  </tr>
                </tbody>
              </n-table>
            </div>
          </n-card>
        </div>
      </n-spin>
    </n-drawer-content>
  </n-drawer>
</template>

<style scoped>
.detail-body { display: flex; flex-direction: column; gap: 14px; }
.detail-head { display: flex; align-items: center; flex-wrap: wrap; gap: 10px; }
.detail-name { margin: 0; font-size: 18px; font-weight: 700; color: #0f172a; }
.detail-cat { font-size: 12px; color: #64748b; }
.mini-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; }
.mini-card { border: 1px solid #dfe7f3; border-radius: 12px; padding: 12px; background: #ffffff; }
.mini-label { font-size: 12px; color: #64748b; font-weight: 600; }
.mini-value { margin-top: 8px; font-size: 22px; font-weight: 800; color: #0f172a; }
.mini-note { margin-top: 4px; font-size: 11px; color: #94a3b8; min-height: 14px; }
.mini-blue { color: #2563eb; }
.mini-green { color: #059669; }
.panel-card { border-radius: 12px; }
.detail-grid-2 { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; }
.table-scroll { overflow-x: auto; }
.nowrap { white-space: nowrap; }

@media (max-width: 860px) {
  .detail-grid-2 { grid-template-columns: 1fr; }
  .mini-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
</style>
