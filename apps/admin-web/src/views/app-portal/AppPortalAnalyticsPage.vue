<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue';
import {
  NCard, NButton, NButtonGroup, NSelect, NDatePicker, NSwitch, NSpin, NTable, NTag, NEmpty, NPagination, NTabs, NTabPane, useMessage,
} from 'naive-ui';
import { fetchPortalCategories } from '@/api/appPortal';
import {
  exportAnalyticsApps,
  fetchAnalyticsAppDetail,
  fetchAnalyticsApps,
  fetchAnalyticsOverview,
  type AnalyticsAppDetail,
  type AnalyticsAppsPage,
  type AnalyticsOpenModeFilter,
  type AnalyticsOverview,
  type AnalyticsSortBy,
} from '@/api/appPortalAnalytics';
import { t } from '@/composables/i18n';
import TrendLineChart from './analytics/TrendLineChart.vue';
import HourlyBarChart from './analytics/HourlyBarChart.vue';
import HorizontalBars from './analytics/HorizontalBars.vue';
import AnalyticsHealthPanel from './analytics/AnalyticsHealthPanel.vue';
import AnalyticsAppDetailDrawer from './analytics/AnalyticsAppDetailDrawer.vue';
import { formatDuration, formatChangePct, formatDateTime } from './analytics/format';

const message = useMessage();

const rangeType = ref<'today' | '7d' | '30d' | 'custom'>('7d');
const customRange = ref<[number, number] | null>(null);
const categoryId = ref('');
const openMode = ref<AnalyticsOpenModeFilter>('all');
const autoRefresh = ref(true);
const activeTab = ref<'overview' | 'apps' | 'users' | 'health'>('overview');

const categories = ref<{ id: string; name: string }[]>([]);
const categoryOptions = computed(() => [
  { label: t('portalAnalytics.allCategories'), value: '' },
  ...categories.value.map(c => ({ label: c.name, value: c.id })),
]);
const openModeOptions = computed(() => [
  { label: t('portalAnalytics.allOpenModes'), value: 'all' },
  { label: t('portalAnalytics.modeIframe'), value: 'iframe' },
  { label: t('portalAnalytics.modeWindow'), value: 'window' },
]);

const overview = ref<AnalyticsOverview | null>(null);
const loadingOverview = ref(false);
const table = ref<AnalyticsAppsPage | null>(null);
const loadingTable = ref(false);
const exporting = ref(false);

const tableKeyword = ref('');
const debouncedKeyword = ref('');
const sortBy = ref<AnalyticsSortBy>('opens');
const sortOrder = ref<'asc' | 'desc'>('desc');
const page = ref(1);
const pageSize = ref(10);

const drawerShow = ref(false);
const drawerLoading = ref(false);
const drawerDetail = ref<AnalyticsAppDetail | null>(null);

const timeParams = computed(() => {
  const now = Date.now();
  if (rangeType.value === 'today') {
    const d = new Date();
    return { start: new Date(d.getFullYear(), d.getMonth(), d.getDate()).toISOString(), end: new Date(now).toISOString() };
  }
  if (rangeType.value === '7d') {
    return { start: new Date(now - 7 * 86400_000).toISOString(), end: new Date(now).toISOString() };
  }
  if (rangeType.value === '30d') {
    return { start: new Date(now - 30 * 86400_000).toISOString(), end: new Date(now).toISOString() };
  }
  if (customRange.value) {
    const start = new Date(new Date(customRange.value[0]).setHours(0, 0, 0, 0)).toISOString();
    const end = new Date(new Date(customRange.value[1]).setHours(0, 0, 0, 0) + 86400_000).toISOString();
    return { start, end };
  }
  return null;
});

const baseParams = computed(() => ({
  start: timeParams.value?.start || '',
  end: timeParams.value?.end || '',
  categoryId: categoryId.value,
  openMode: openMode.value,
}));

const appParams = computed(() => ({
  ...baseParams.value,
  keyword: debouncedKeyword.value.trim(),
  sortBy: sortBy.value,
  sortOrder: sortOrder.value,
  page: page.value,
  pageSize: pageSize.value,
}));

const kpiCards = computed(() => {
  const s = overview.value?.summary;
  const openChange = formatChangePct(s?.openChangePct);
  const userChange = formatChangePct(s?.userChangePct);
  return [
    {
      key: 'opens', label: t('portalAnalytics.kpiOpens'), value: String(s?.opens ?? 0), cls: 'text-blue',
      sub: openChange ? `${openChange} · ${t('portalAnalytics.vsPrevPeriod')}` : '',
    },
    {
      key: 'users', label: t('portalAnalytics.kpiUsers'), value: String(s?.users ?? 0), cls: 'text-teal',
      sub: userChange ? `${userChange} · ${t('portalAnalytics.vsPrevPeriod')}` : '',
    },
    { key: 'avg', label: t('portalAnalytics.kpiAvgOpens'), value: String(s?.avgOpensPerUser ?? 0), cls: 'text-indigo', sub: '' },
    { key: 'dur', label: t('portalAnalytics.kpiAvgDuration'), value: formatDuration(s?.avgDurationSeconds ?? 0), cls: 'text-green', sub: t('portalAnalytics.kpiAvgDurationNote') },
    {
      key: 'err', label: t('portalAnalytics.kpiLoadErrors'), value: String(s?.loadTimeoutCount ?? 0),
      cls: s?.loadTimeoutCount ? 'text-orange' : 'text-green',
      sub: `${t('portalAnalytics.loadSuccessRate')} ${s?.loadSuccessRate ?? 100}%`,
    },
  ];
});

async function loadOverview(silent = false) {
  if (!timeParams.value) return;
  if (!silent) loadingOverview.value = true;
  try {
    overview.value = await fetchAnalyticsOverview(baseParams.value);
  } catch {
    if (!silent) message.error(t('portalAnalytics.loadFailed'));
  } finally {
    loadingOverview.value = false;
  }
}

async function loadApps(silent = false) {
  if (!timeParams.value) return;
  if (!silent) loadingTable.value = true;
  try {
    table.value = await fetchAnalyticsApps(appParams.value);
  } catch {
    if (!silent) message.error(t('portalAnalytics.loadFailed'));
  } finally {
    loadingTable.value = false;
  }
}

function loadAll(silent = false) {
  void loadOverview(silent);
  void loadApps(silent);
}

function statusLabel(status: string) {
  return status === 'active' ? t('portalAnalytics.statusActive')
    : status === 'deleted' ? t('portalAnalytics.statusDeleted') : t('portalAnalytics.statusDisabled');
}
function statusTagType(status: string): 'success' | 'default' | 'error' {
  return status === 'active' ? 'success' : status === 'deleted' ? 'error' : 'default';
}

function toggleSort(key: AnalyticsSortBy) {
  if (sortBy.value === key) sortOrder.value = sortOrder.value === 'desc' ? 'asc' : 'desc';
  else {
    sortBy.value = key;
    sortOrder.value = 'desc';
  }
}
function sortMark(key: AnalyticsSortBy) {
  if (sortBy.value !== key) return '';
  return sortOrder.value === 'desc' ? ' ↓' : ' ↑';
}

async function openDetail(appId: string) {
  drawerShow.value = true;
  drawerLoading.value = true;
  try {
    drawerDetail.value = await fetchAnalyticsAppDetail(appId, baseParams.value);
  } catch {
    message.error(t('portalAnalytics.loadFailed'));
  } finally {
    drawerLoading.value = false;
  }
}

async function doExport() {
  exporting.value = true;
  try {
    const blob = await exportAnalyticsApps({
      ...baseParams.value,
      keyword: debouncedKeyword.value.trim(),
      sortBy: sortBy.value,
      sortOrder: sortOrder.value,
      page: 1,
      pageSize: 100,
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `app-analytics-${Date.now()}.xlsx`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  } catch {
    message.error(t('portalAnalytics.loadFailed'));
  } finally {
    exporting.value = false;
  }
}

let refreshTimer: ReturnType<typeof setInterval> | null = null;
let keywordTimer: ReturnType<typeof setTimeout> | null = null;

watch(tableKeyword, (val) => {
  if (keywordTimer) clearTimeout(keywordTimer);
  keywordTimer = setTimeout(() => {
    debouncedKeyword.value = val;
  }, 300);
});

watch([rangeType, customRange, categoryId, openMode], () => {
  page.value = 1;
  loadAll();
});

watch([debouncedKeyword, sortBy, sortOrder], () => {
  page.value = 1;
  void loadApps();
});

watch([page, pageSize], () => {
  void loadApps();
});

onMounted(async () => {
  try {
    categories.value = await fetchPortalCategories();
  } catch {
    categories.value = [];
  }
  loadAll();
  refreshTimer = setInterval(() => {
    if (autoRefresh.value) loadAll(true);
  }, 15000);
});

onBeforeUnmount(() => {
  if (refreshTimer) clearInterval(refreshTimer);
  if (keywordTimer) clearTimeout(keywordTimer);
});
</script>

<template>
  <div class="analytics-page">
    <div class="analytics-head">
      <div class="head-copy">
        <h1 class="page-title">{{ t('portalAnalytics.title') }}</h1>
        <p class="page-subtitle">{{ t('portalAnalytics.subtitle') }}</p>
      </div>
      <div class="filter-bar">
        <n-button-group size="small">
          <n-button :type="rangeType === 'today' ? 'primary' : 'default'" @click="rangeType = 'today'">{{ t('portalAnalytics.rangeToday') }}</n-button>
          <n-button :type="rangeType === '7d' ? 'primary' : 'default'" @click="rangeType = '7d'">{{ t('portalAnalytics.range7d') }}</n-button>
          <n-button :type="rangeType === '30d' ? 'primary' : 'default'" @click="rangeType = '30d'">{{ t('portalAnalytics.range30d') }}</n-button>
          <n-button :type="rangeType === 'custom' ? 'primary' : 'default'" @click="rangeType = 'custom'">{{ t('portalAnalytics.rangeCustom') }}</n-button>
        </n-button-group>
        <n-date-picker
          v-if="rangeType === 'custom'"
          v-model:value="customRange" type="daterange" size="small" clearable class="custom-range"
          :placeholder="t('portalAnalytics.dateRangePlaceholder')"
        />
        <n-select v-model:value="categoryId" :options="categoryOptions" size="small" class="filter-select" />
        <n-select v-model:value="openMode" :options="openModeOptions" size="small" class="filter-select" />
        <div class="auto-refresh-box">
          <n-switch v-model:value="autoRefresh" size="small" />
          <span class="auto-refresh-text">{{ t('portalAnalytics.autoRefresh') }}</span>
        </div>
        <n-button size="small" @click="loadAll()">{{ t('portalAnalytics.refresh') }}</n-button>
        <n-button size="small" type="primary" :loading="exporting" @click="doExport">{{ t('portalAnalytics.export') }}</n-button>
      </div>
    </div>

    <n-tabs v-model:value="activeTab" type="line" class="analytics-tabs">
      <!-- 总览 -->
      <n-tab-pane name="overview" :tab="t('portalAnalytics.tabOverview')">
        <n-spin :show="loadingOverview">
          <div class="kpi-grid">
            <div v-for="card in kpiCards" :key="card.key" class="kpi-card">
              <div class="kpi-label">{{ card.label }}</div>
              <div class="kpi-value" :class="card.cls">{{ card.value }}</div>
              <div v-if="card.sub" class="kpi-sub" :title="card.sub">{{ card.sub }}</div>
            </div>
          </div>

          <div class="panel-grid section-block">
            <n-card size="small" :title="t('portalAnalytics.trendTitle')" class="panel-card">
              <TrendLineChart v-if="overview" :points="overview.trend" />
            </n-card>
            <n-card size="small" :title="t('portalAnalytics.hourlyTitle')" class="panel-card">
              <HourlyBarChart v-if="overview" :items="overview.hourly" />
            </n-card>
          </div>
        </n-spin>
      </n-tab-pane>

      <!-- 应用使用明细 -->
      <n-tab-pane name="apps" :tab="t('portalAnalytics.tabApps')">
        <n-card size="small" :title="t('portalAnalytics.tableTitle')" class="panel-card">
          <template #header-extra>
            <span class="table-tip">{{ t('portalAnalytics.clickRowTip') }}</span>
          </template>
          <div class="table-toolbar">
            <input
              v-model="tableKeyword" type="text" class="table-search"
              :placeholder="t('portalAnalytics.tableKeywordPlaceholder')"
            />
          </div>
          <n-spin :show="loadingTable">
            <div class="table-scroll">
              <n-table size="small" :single-line="false">
                <thead>
                  <tr>
                    <th>{{ t('portalAnalytics.colApp') }}</th>
                    <th>{{ t('portalAnalytics.colCategory') }}</th>
                    <th>{{ t('portalAnalytics.colStatus') }}</th>
                    <th>{{ t('portalAnalytics.colOpenMode') }}</th>
                    <th class="sortable-th" @click="toggleSort('opens')">{{ t('portalAnalytics.colOpens') }}{{ sortMark('opens') }}</th>
                    <th class="sortable-th" @click="toggleSort('users')">{{ t('portalAnalytics.colUsers') }}{{ sortMark('users') }}</th>
                    <th>{{ t('portalAnalytics.colAvgOpens') }}</th>
                    <th class="sortable-th" @click="toggleSort('avgDuration')">{{ t('portalAnalytics.colAvgDuration') }}{{ sortMark('avgDuration') }}</th>
                    <th class="sortable-th" @click="toggleSort('share')">{{ t('portalAnalytics.colShare') }}{{ sortMark('share') }}</th>
                    <th>{{ t('portalAnalytics.colChange') }}</th>
                    <th>{{ t('portalAnalytics.colLastUsed') }}</th>
                  </tr>
                </thead>
                <tbody>
                  <tr
                    v-for="row in (table?.items || [])" :key="row.appId"
                    class="clickable-row" @click="openDetail(row.appId)"
                  >
                    <td class="app-name-cell font-strong" :title="row.name">{{ row.name }}</td>
                    <td>{{ row.categoryName || '—' }}</td>
                    <td><n-tag size="tiny" :type="statusTagType(row.status)" :bordered="false">{{ statusLabel(row.status) }}</n-tag></td>
                    <td>{{ row.openMode === 'window' ? t('portalAnalytics.modeWindow') : t('portalAnalytics.modeIframe') }}</td>
                    <td class="font-strong">{{ row.opens }}</td>
                    <td>{{ row.users }}</td>
                    <td>{{ row.avgOpensPerUser }}</td>
                    <td>{{ row.openMode === 'window' && !row.avgDurationSeconds ? '—' : formatDuration(row.avgDurationSeconds) }}</td>
                    <td>
                      <div class="share-cell">
                        <div class="share-track"><div class="share-fill" :style="{ width: `${row.sharePct}%` }" /></div>
                        <span class="share-text">{{ row.sharePct }}%</span>
                      </div>
                    </td>
                    <td>
                      <span v-if="row.changePct !== null" :class="row.changePct > 0 ? 'change-up' : row.changePct < 0 ? 'change-down' : ''">{{ formatChangePct(row.changePct) }}</span>
                      <span v-else class="text-muted">{{ row.opens > 0 && row.prevOpens === 0 ? t('portalAnalytics.newTag') : '—' }}</span>
                    </td>
                    <td class="nowrap text-muted">{{ formatDateTime(row.lastUsedAt) }}</td>
                  </tr>
                </tbody>
              </n-table>
            </div>
            <n-empty v-if="!loadingTable && !table?.items.length" :description="t('portalAnalytics.noData')" class="empty-block" />
            <div class="pagination-row">
              <n-pagination
                v-model:page="page" :page-size="pageSize" :item-count="table?.total || 0"
                :page-sizes="[10, 20, 50]" size="small" show-size-picker
                @update:page-size="(s) => { pageSize = s; page = 1; }"
              />
            </div>
          </n-spin>
        </n-card>
      </n-tab-pane>

      <!-- 部门与用户 -->
      <n-tab-pane name="users" :tab="t('portalAnalytics.tabUsers')">
        <n-spin :show="loadingOverview">
          <div class="panel-grid">
            <n-card size="small" :title="t('portalAnalytics.deptTitle')" class="panel-card">
              <HorizontalBars
                :items="(overview?.departments || []).map(d => ({ label: d.deptName, opens: d.opens, users: d.users }))"
              />
            </n-card>
            <n-card size="small" :title="t('portalAnalytics.recentTitle')" class="panel-card">
              <div class="recent-scroll table-scroll">
                <n-table size="small" :bordered="false">
                  <thead>
                    <tr><th>{{ t('portalAnalytics.colUser') }}</th><th>{{ t('portalAnalytics.colApp') }}</th><th>{{ t('portalAnalytics.colType') }}</th><th>{{ t('portalAnalytics.colTime') }}</th></tr>
                  </thead>
                  <tbody>
                    <tr v-for="r in (overview?.recent || [])" :key="r.id">
                      <td class="nowrap">{{ r.userName }}</td>
                      <td class="cell-ellipsis" :title="r.appName">{{ r.appName }}</td>
                      <td><n-tag size="tiny" :bordered="false">{{ r.openMode === 'window' ? t('portalAnalytics.modeWindow') : t('portalAnalytics.modeIframe') }}</n-tag></td>
                      <td class="nowrap text-muted">{{ formatDateTime(r.startedAt) }}</td>
                    </tr>
                  </tbody>
                </n-table>
              </div>
            </n-card>
          </div>
        </n-spin>

        <n-card size="small" :title="t('portalAnalytics.topUsersTitle')" class="panel-card section-block">
          <div class="table-scroll">
            <n-table size="small" :single-line="false">
              <thead>
                <tr><th class="idx-col">#</th><th>{{ t('portalAnalytics.colUser') }}</th><th>{{ t('portalAnalytics.colDept') }}</th><th>{{ t('portalAnalytics.colOpens') }}</th><th>{{ t('portalAnalytics.colTotalDuration') }}</th></tr>
              </thead>
              <tbody>
                <tr v-for="(u, idx) in (overview?.topUsers || [])" :key="u.userId || idx">
                  <td>{{ idx + 1 }}</td>
                  <td>{{ u.userName }}</td>
                  <td>{{ u.deptName || '—' }}</td>
                  <td>{{ u.opens }}</td>
                  <td>{{ formatDuration(u.durationSeconds) }}</td>
                </tr>
              </tbody>
            </n-table>
          </div>
          <n-empty v-if="!(overview?.topUsers || []).length" size="small" :description="t('portalAnalytics.noData')" class="empty-block" />
        </n-card>
      </n-tab-pane>

      <!-- 运维健康 -->
      <n-tab-pane name="health" :tab="t('portalAnalytics.tabHealth')">
        <div class="section-block">
          <h2 class="section-title">{{ t('portalAnalytics.healthTitle') }}</h2>
          <AnalyticsHealthPanel
            :health="overview?.health || { zeroClickApps: [], loadErrors: [], jumpOutTop: [] }"
          />
        </div>
      </n-tab-pane>
    </n-tabs>

    <AnalyticsAppDetailDrawer
      v-model:show="drawerShow" :loading="drawerLoading" :detail="drawerDetail"
    />
  </div>
</template>

<style scoped>
.analytics-page {
  display: flex;
  flex-direction: column;
  gap: 14px;
  height: calc(100vh - 92px);
  min-height: 0;
  padding: 12px 16px 16px;
  box-sizing: border-box;
  overflow-y: auto;
}
.analytics-head { display: flex; align-items: flex-start; justify-content: space-between; flex-wrap: wrap; gap: 12px; }
.analytics-tabs :deep(.n-tabs-nav) { margin-bottom: 6px; }
.analytics-tabs :deep(.n-tabs-tab) { font-size: 14px; font-weight: 600; }
.analytics-tabs :deep(.n-tabs-pane-wrapper) { overflow: visible; }
.analytics-tabs :deep(.n-tab-pane) { display: flex; flex-direction: column; gap: 14px; }
.analytics-tabs :deep(.n-tab-pane > .n-spin-container > .n-spin-content) { display: flex; flex-direction: column; gap: 14px; }
.head-copy { min-width: 240px; }
.page-title { margin: 0; font-size: 20px; font-weight: 700; color: #0f172a; }
.page-subtitle { margin: 5px 0 0; font-size: 12px; color: #64748b; line-height: 1.5; }

.filter-bar { display: flex; align-items: center; flex-wrap: wrap; gap: 8px; }
.filter-select { width: 136px; }
.custom-range { width: 230px; max-width: 100%; }
.auto-refresh-box { display: inline-flex; align-items: center; gap: 6px; font-size: 12px; color: #64748b; }

.kpi-grid { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 12px; }
.kpi-card { min-height: 112px; padding: 14px 16px; border: 1px solid #dfe7f3; border-radius: 12px; background: #ffffff; box-sizing: border-box; }
.kpi-label { font-size: 13px; font-weight: 600; color: #64748b; }
.kpi-value { margin-top: 12px; font-size: 26px; font-weight: 800; line-height: 1.15; }
.kpi-sub { margin-top: 8px; font-size: 11px; color: #64748b; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

.text-blue { color: #2563eb; }
.text-teal { color: #0d9488; }
.text-indigo { color: #4f46e5; }
.text-green { color: #059669; }
.text-orange { color: #ea580c; }

.panel-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; align-items: start; }
.panel-card { border-radius: 12px; }
.section-block { margin-top: 0; }

.table-tip { font-size: 12px; color: #94a3b8; }
.table-toolbar { display: flex; align-items: center; margin-bottom: 10px; }
.table-search { width: 220px; height: 30px; border: 1px solid #d7e0ef; border-radius: 8px; padding: 0 10px; font-size: 12px; outline: none; background: #fff; color: #0f172a; box-sizing: border-box; }
.table-search:focus { border-color: #3b82f6; }

.table-scroll { overflow-x: auto; }
.recent-scroll { max-height: 256px; overflow-y: auto; }
.sortable-th { cursor: pointer; user-select: none; white-space: nowrap; }
.sortable-th:hover { color: #2563eb; }
.clickable-row { cursor: pointer; }
.app-name-cell { max-width: 180px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.font-strong { font-weight: 600; }
.nowrap { white-space: nowrap; }
.text-muted { color: #64748b; font-size: 12px; }
.cell-ellipsis { max-width: 160px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

.share-cell { display: flex; align-items: center; gap: 6px; min-width: 78px; }
.share-track { height: 6px; flex: 1; background: #f1f5f9; border-radius: 999px; overflow: hidden; min-width: 36px; }
.share-fill { height: 100%; background: #3b82f6; border-radius: 999px; }
.share-text { font-size: 11px; color: #64748b; }
.change-up { color: #059669; font-weight: 600; }
.change-down { color: #dc2626; font-weight: 600; }

.pagination-row { display: flex; justify-content: flex-end; margin-top: 12px; }
.empty-block { padding: 16px 0; }
.section-title { margin: 0 0 10px; font-size: 14px; font-weight: 700; color: #1e293b; }

@media (max-width: 1320px) {
  .kpi-grid { grid-template-columns: repeat(3, minmax(0, 1fr)); }
  .panel-grid { grid-template-columns: 1fr; }
}
@media (max-width: 760px) {
  .kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .filter-select { width: 118px; }
  .auto-refresh-text { display: none; }
  .table-tip { display: none; }
}
</style>
