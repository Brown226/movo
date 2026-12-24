<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue';
import {
  NButton,
  NButtonGroup,
  NCard,
  NCheckbox,
  NDrawer,
  NDrawerContent,
  NForm,
  NFormItem,
  NIcon,
  NInput,
  NInputNumber,
  NModal,
  NPopconfirm,
  NSelect,
  NSpace,
  NSwitch,
  NTag,
  NEmpty,
  NSpin,
  NTable,
  useMessage,
} from 'naive-ui';
import {
  AddOutline,
  GridOutline,
  PencilOutline,
  TrashOutline,
  FolderOpenOutline,
  AppsOutline,
  OpenOutline,
  ListOutline,
  BusinessOutline,
} from '@vicons/ionicons5';
import {
  createPortalApp,
  createPortalCategory,
  deletePortalApp,
  deletePortalCategory,
  fetchPortalApps,
  fetchPortalCategories,
  fetchPortalSummary,
  updatePortalApp,
  updatePortalCategory,
  type AppDraft,
  type CategoryDraft,
  type PortalApp,
  type PortalCategory,
  type PortalSummary,
  type VisibilityScope,
} from '@/api/appPortal';
import ScopeSelector from '@/components/app-portal/ScopeSelector.vue';
import { ICON_MAP, PORTAL_ICONS, PRESET_COLORS } from './portalIcons';
import { t } from '@/composables/i18n';

const message = useMessage();

const loading = ref(false);
const summary = ref<PortalSummary | null>(null);
const categories = ref<PortalCategory[]>([]);
const apps = ref<PortalApp[]>([]);
const selectedCategoryId = ref<string>(''); // '' = 全部应用
const viewMode = ref<'card' | 'table'>('card');
const keyword = ref('');
const statusFilter = ref<string>('');

// Category modal
const categoryModalOpen = ref(false);
const editingCategoryId = ref<string>('');
const savingCategory = ref(false);
const categoryForm = reactive<CategoryDraft>(emptyCategoryDraft());

function emptyCategoryDraft(): CategoryDraft {
  return {
    name: '',
    description: '',
    icon: 'grid',
    color: '#1d4ed8',
    displayOrder: (categories.value.length + 1) * 10,
    status: 'active',
    visibility: { scopeType: 'all', departmentIds: [], roleIds: [] },
  };
}

// App drawer
const appDrawerOpen = ref(false);
const editingAppId = ref<string>('');
const savingApp = ref(false);
const appForm = reactive<AppDraft>(emptyAppDraft());

function emptyAppDraft(categoryId = ''): AppDraft {
  return {
    categoryId: categoryId || categories.value[0]?.id || '',
    name: '',
    description: '',
    icon: 'apps',
    iconUrl: '',
    iconColor: '#1d4ed8',
    url: '',
    openMode: 'iframe',
    displayOrder: (apps.value.length + 1) * 10,
    status: 'active',
    visibility: { scopeType: 'all', departmentIds: [], roleIds: [] },
    tags: [],
  };
}

const categoryMap = computed(() => Object.fromEntries(categories.value.map((c) => [c.id, c])));

const filteredApps = computed(() => {
  const kw = keyword.value.trim().toLowerCase();
  return apps.value.filter((item) => {
    if (selectedCategoryId.value && item.categoryId !== selectedCategoryId.value) return false;
    if (statusFilter.value && item.status !== statusFilter.value) return false;
    if (kw && !item.name.toLowerCase().includes(kw) && !item.description.toLowerCase().includes(kw)) return false;
    return true;
  });
});

const currentCategoryTitle = computed(() => {
  if (!selectedCategoryId.value) return t('portalApps.allCategories');
  return categoryMap.value[selectedCategoryId.value]?.name || '';
});

function scopeMissing(visibility: VisibilityScope): boolean {
  return visibility.scopeType === 'scoped' && !visibility.departmentIds.length && !visibility.roleIds.length;
}

function iconComponent(key: string) {
  return ICON_MAP[key] || ICON_MAP.apps;
}

const categoryIconOptions = computed(() => PORTAL_ICONS.map((i) => ({ label: i.label, value: i.key })));
const openModeOptions = computed(() => [
  { label: t('portalApps.openModeIframe'), value: 'iframe' },
  { label: t('portalApps.openModeWindow'), value: 'window' },
]);
const statusOptions = computed(() => [
  { label: t('portalApps.enabled'), value: 'active' },
  { label: t('portalApps.disabled'), value: 'disabled' },
]);

const metricCards = computed(() => [
  { key: 'apps', label: t('portalApps.metricApps'), value: summary.value?.appCount ?? 0, color: 'blue' },
  { key: 'enabled', label: t('portalApps.metricEnabled'), value: summary.value?.activeAppCount ?? 0, color: 'green' },
  { key: 'categories', label: t('portalApps.metricCategories'), value: summary.value?.categoryCount ?? 0, color: 'purple' },
  { key: 'scoped', label: t('portalApps.metricScoped'), value: summary.value?.scopedCount ?? 0, color: 'amber' },
]);

async function loadAll() {
  loading.value = true;
  try {
    const [cats, appRows, sum] = await Promise.all([
      fetchPortalCategories(),
      fetchPortalApps(),
      fetchPortalSummary(),
    ]);
    categories.value = cats;
    apps.value = appRows;
    summary.value = sum;
  } catch (err: any) {
    message.error(err?.response?.data?.detail || err?.message || '加载失败');
  } finally {
    loading.value = false;
  }
}

function openCreateCategory() {
  editingCategoryId.value = '';
  Object.assign(categoryForm, emptyCategoryDraft());
  categoryModalOpen.value = true;
}

function openEditCategory(cat: PortalCategory) {
  editingCategoryId.value = cat.id;
  Object.assign(categoryForm, {
    name: cat.name,
    description: cat.description,
    icon: cat.icon,
    color: cat.color || '#1d4ed8',
    displayOrder: cat.displayOrder,
    status: cat.status,
    visibility: { ...cat.visibility },
  });
  categoryModalOpen.value = true;
}

async function saveCategory() {
  if (!categoryForm.name.trim()) {
    message.warning('请填写分类名称');
    return;
  }
  if (scopeMissing(categoryForm.visibility)) {
    message.warning(t('portalApps.scopeRequired'));
    return;
  }
  savingCategory.value = true;
  try {
    if (editingCategoryId.value) {
      await updatePortalCategory(editingCategoryId.value, categoryForm);
    } else {
      await createPortalCategory(categoryForm);
    }
    message.success(t('portalApps.saveSuccess'));
    categoryModalOpen.value = false;
    await loadAll();
  } catch (err: any) {
    message.error(err?.response?.data?.detail || '保存失败');
  } finally {
    savingCategory.value = false;
  }
}

async function removeCategory(cat: PortalCategory) {
  try {
    await deletePortalCategory(cat.id);
    message.success(t('portalApps.deleteSuccess'));
    if (selectedCategoryId.value === cat.id) selectedCategoryId.value = '';
    await loadAll();
  } catch (err: any) {
    message.error(err?.response?.data?.detail || '删除失败');
  }
}

function openCreateApp(categoryId?: string) {
  editingAppId.value = '';
  const presetCat = categoryId || selectedCategoryId.value || categories.value[0]?.id || '';
  Object.assign(appForm, emptyAppDraft(presetCat));
  appDrawerOpen.value = true;
}

function openEditApp(app: PortalApp) {
  editingAppId.value = app.id;
  Object.assign(appForm, {
    categoryId: app.categoryId,
    name: app.name,
    description: app.description,
    icon: app.icon || 'apps',
    iconUrl: app.iconUrl || '',
    iconColor: app.iconColor || '#1d4ed8',
    url: app.url,
    openMode: app.openMode,
    displayOrder: app.displayOrder,
    status: app.status,
    visibility: { ...app.visibility },
    tags: [...(app.tags || [])],
  });
  appDrawerOpen.value = true;
}

async function saveApp() {
  if (!appForm.name.trim()) {
    message.warning('请填写应用名称');
    return;
  }
  if (!appForm.categoryId) {
    message.warning('请选择所属分类');
    return;
  }
  if (!appForm.url.trim()) {
    message.warning('请填写访问地址');
    return;
  }
  if (scopeMissing(appForm.visibility)) {
    message.warning(t('portalApps.scopeRequired'));
    return;
  }
  savingApp.value = true;
  try {
    if (editingAppId.value) {
      await updatePortalApp(editingAppId.value, appForm);
    } else {
      await createPortalApp(appForm);
    }
    message.success(t('portalApps.saveSuccess'));
    appDrawerOpen.value = false;
    await loadAll();
  } catch (err: any) {
    message.error(err?.response?.data?.detail || '保存失败');
  } finally {
    savingApp.value = false;
  }
}

async function toggleAppStatus(app: PortalApp, enabled: boolean) {
  try {
    await updatePortalApp(app.id, {
      categoryId: app.categoryId,
      name: app.name,
      description: app.description,
      icon: app.icon,
      iconUrl: app.iconUrl || '',
      iconColor: app.iconColor,
      url: app.url,
      openMode: app.openMode,
      displayOrder: app.displayOrder,
      status: enabled ? 'active' : 'disabled',
      visibility: app.visibility,
      tags: app.tags,
    });
    app.status = enabled ? 'active' : 'disabled';
    summary.value = await fetchPortalSummary();
  } catch (err: any) {
    message.error(err?.response?.data?.detail || '状态更新失败');
  }
}

async function removeApp(app: PortalApp) {
  try {
    await deletePortalApp(app.id);
    message.success(t('portalApps.deleteSuccess'));
    await loadAll();
  } catch (err: any) {
    message.error(err?.response?.data?.detail || '删除失败');
  }
}

function openPreview(app: PortalApp) {
  window.open(app.url, '_blank', 'noopener,noreferrer');
}

function visibilityLabel(app: PortalApp) {
  return app.visibility.scopeType === 'scoped' ? t('portalApps.visibilityScoped') : t('portalApps.visibilityAll');
}

onMounted(loadAll);
</script>

<template>
  <div class="page-stack app-portal-page">
    <!-- 指标卡 -->
    <div class="metrics-row">
      <n-card
        v-for="item in metricCards"
        :key="item.key"
        class="metric-card"
        :bordered="false"
        size="small"
      >
        <div class="metric-main">
          <span class="metric-icon" :class="`metric-${item.color}`">
            <n-icon size="24" :component="item.key === 'categories' ? FolderOpenOutline : item.key === 'scoped' ? BusinessOutline : AppsOutline" />
          </span>
          <div>
            <div class="metric-label">{{ item.label }}</div>
            <div class="metric-value">{{ item.value }}</div>
          </div>
        </div>
      </n-card>
    </div>

    <div class="portal-body">
      <!-- 左侧分类面板 -->
      <n-card class="category-panel shell-card" :bordered="false" size="small">
        <div class="panel-header">
          <span class="panel-title">应用分类</span>
          <n-button type="primary" size="tiny" secondary @click="openCreateCategory">
            <template #icon><n-icon :component="AddOutline" /></template>
            {{ t('portalApps.addCategory') }}
          </n-button>
        </div>

        <div class="category-list">
          <div
            class="category-item"
            :class="{ active: selectedCategoryId === '' }"
            @click="selectedCategoryId = ''"
          >
            <div class="cat-left">
              <n-icon size="18"><AppsOutline /></n-icon>
              <span class="cat-name">{{ t('portalApps.allCategories') }}</span>
            </div>
            <span class="cat-count">{{ apps.length }}</span>
          </div>

          <div
            v-for="cat in categories"
            :key="cat.id"
            class="category-item"
            :class="{ active: selectedCategoryId === cat.id, disabled: cat.status === 'disabled' }"
            @click="selectedCategoryId = cat.id"
          >
            <div class="cat-left">
              <n-icon size="18" :color="cat.color || '#2563eb'">
                <component :is="iconComponent(cat.icon)" />
              </n-icon>
              <div class="cat-info">
                <span class="cat-name">{{ cat.name }}</span>
                <n-tag v-if="cat.status === 'disabled'" size="tiny" :bordered="false" type="warning">停用</n-tag>
                <n-tag v-else-if="cat.visibility.scopeType === 'scoped'" size="tiny" :bordered="false" type="info">定向</n-tag>
              </div>
            </div>
            <div class="cat-actions">
              <span class="cat-count">{{ cat.appCount }}</span>
              <n-button quaternary circle size="tiny" @click.stop="openEditCategory(cat)">
                <template #icon><n-icon :component="PencilOutline" /></template>
              </n-button>
              <n-popconfirm @positive-click="removeCategory(cat)">
                <template #trigger>
                  <n-button quaternary circle size="tiny" type="error" @click.stop>
                    <template #icon><n-icon :component="TrashOutline" /></template>
                  </n-button>
                </template>
                {{ t('portalApps.deleteCatConfirm') }}
              </n-popconfirm>
            </div>
          </div>

          <n-empty
            v-if="!categories.length"
            :description="t('portalApps.categoryEmpty')"
            size="small"
            class="cat-empty"
          />
        </div>
      </n-card>

      <!-- 右侧应用列表 -->
      <n-card class="apps-panel shell-card" :bordered="false" size="small">
        <div class="apps-toolbar">
          <div class="toolbar-left">
            <span class="panel-title">{{ currentCategoryTitle }}</span>
            <n-tag size="small" :bordered="false" type="info">{{ filteredApps.length }}</n-tag>
          </div>
          <div class="toolbar-right">
            <n-input
              v-model:value="keyword"
              clearable
              placeholder="搜索应用名称或简介"
              style="width: 210px"
              size="small"
            />
            <n-select
              v-model:value="statusFilter"
              clearable
              :options="statusOptions"
              placeholder="状态"
              size="small"
              style="width: 110px"
            />
            <n-button-group size="small">
              <n-button :type="viewMode === 'card' ? 'primary' : 'default'" :secondary="viewMode !== 'card'" @click="viewMode = 'card'">
                <n-icon><GridOutline /></n-icon>
              </n-button>
              <n-button :type="viewMode === 'table' ? 'primary' : 'default'" :secondary="viewMode !== 'table'" @click="viewMode = 'table'">
                <n-icon><ListOutline /></n-icon>
              </n-button>
            </n-button-group>
            <n-button type="primary" size="small" :disabled="!categories.length" @click="openCreateApp()">
              <template #icon><n-icon :component="AddOutline" /></template>
              {{ t('portalApps.addApp') }}
            </n-button>
          </div>
        </div>

        <n-spin :show="loading">
          <n-empty
            v-if="!filteredApps.length"
            :description="!categories.length ? '请先添加应用分类' : t('portalApps.appEmpty')"
            class="app-empty"
          >
            <template v-if="categories.length" #extra>
              <n-button type="primary" size="small" @click="openCreateApp()">{{ t('portalApps.addApp') }}</n-button>
            </template>
          </n-empty>

          <!-- 卡片视图 -->
          <div v-else-if="viewMode === 'card'" class="app-card-grid">
            <div v-for="app in filteredApps" :key="app.id" class="app-card" :class="{ disabled: app.status === 'disabled' }">
              <div class="app-card-top">
                <div class="app-icon-box" :style="{ backgroundColor: `${app.iconColor || '#1d4ed8'}14`, color: app.iconColor || '#1d4ed8' }">
                  <img v-if="app.iconUrl" :src="app.iconUrl" alt="" />
                  <n-icon v-else size="26"><component :is="iconComponent(app.icon)" /></n-icon>
                </div>
                <div class="app-head-text">
                  <div class="app-title-row">
                    <span class="app-name" :title="app.name">{{ app.name }}</span>
                    <n-tag size="tiny" :bordered="false">{{ app.openMode === 'iframe' ? t('portalApps.openIframeShort') : t('portalApps.openWindowShort') }}</n-tag>
                  </div>
                  <div class="app-desc" :title="app.description">{{ app.description || '暂无简介' }}</div>
                </div>
              </div>

              <div class="app-meta-row">
                <span class="meta-category">{{ categoryMap[app.categoryId]?.name || '-' }}</span>
                <span class="meta-dot">·</span>
                <span :class="app.visibility.scopeType === 'scoped' ? 'scope-scoped' : ''">{{ visibilityLabel(app) }}</span>
              </div>

              <div class="app-card-footer">
                <n-switch
                  size="small"
                  :value="app.status === 'active'"
                  @update:value="(val) => toggleAppStatus(app, val)"
                />
                <div class="app-actions">
                  <n-button text size="tiny" tag="a" :href="app.url" target="_blank" type="primary">
                    {{ t('portalApps.openLink') }}
                  </n-button>
                  <n-button quaternary size="tiny" @click="openEditApp(app)">编辑</n-button>
                  <n-popconfirm @positive-click="removeApp(app)">
                    <template #trigger>
                      <n-button quaternary size="tiny" type="error">删除</n-button>
                    </template>
                    {{ t('portalApps.deleteConfirm') }}
                  </n-popconfirm>
                </div>
              </div>
            </div>
          </div>

          <!-- 表格视图 -->
          <div v-else class="app-table">
            <n-table :bordered="false" :single-line="false" size="small">
              <thead>
                <tr>
                  <th>应用</th>
                  <th>分类</th>
                  <th>访问地址</th>
                  <th>打开方式</th>
                  <th>可见范围</th>
                  <th>状态</th>
                  <th style="width: 160px">{{ t('portalApps.actions') }}</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="app in filteredApps" :key="app.id">
                  <td>
                    <div style="display: flex; align-items: center; gap: 8px">
                      <n-icon size="20" :color="app.iconColor || '#1d4ed8'"><component :is="iconComponent(app.icon)" /></n-icon>
                      <span style="font-weight: 500">{{ app.name }}</span>
                    </div>
                  </td>
                  <td>{{ categoryMap[app.categoryId]?.name || '-' }}</td>
                  <td><span style="font-size: 12px; color: #64748b">{{ app.url }}</span></td>
                  <td>{{ app.openMode === 'iframe' ? t('portalApps.openIframeShort') : t('portalApps.openWindowShort') }}</td>
                  <td>
                    <n-tag size="tiny" :type="app.visibility.scopeType === 'scoped' ? 'warning' : 'success'" :bordered="false">
                      {{ visibilityLabel(app) }}
                    </n-tag>
                  </td>
                  <td><n-switch size="small" :value="app.status === 'active'" @update:value="(val) => toggleAppStatus(app, val)" /></td>
                  <td>
                    <n-space :size="8">
                      <n-button text type="primary" size="small" @click="openEditApp(app)">编辑</n-button>
                      <n-button text type="info" size="small" @click="openPreview(app)">打开</n-button>
                      <n-popconfirm @positive-click="removeApp(app)">
                        <template #trigger>
                          <n-button text type="error" size="small">删除</n-button>
                        </template>
                        {{ t('portalApps.deleteConfirm') }}
                      </n-popconfirm>
                    </n-space>
                  </td>
                </tr>
              </tbody>
            </n-table>
          </div>
        </n-spin>
      </n-card>
    </div>

    <!-- 分类编辑弹窗 -->
    <n-modal v-model:show="categoryModalOpen" preset="card" :title="editingCategoryId ? t('portalApps.editCategory') : t('portalApps.addCategory')" style="width: 560px">
      <n-form label-placement="top" @submit.prevent>
        <n-form-item :label="t('portalApps.categoryName')" required>
          <n-input v-model:value="categoryForm.name" placeholder="如：通用办公助手、核电工艺助手、综合办助手" maxlength="60" show-count />
        </n-form-item>
        <n-form-item :label="t('portalApps.description')">
          <n-input v-model:value="categoryForm.description" type="textarea" :rows="2" maxlength="300" />
        </n-form-item>
        <div class="form-grid-2">
          <n-form-item :label="t('portalApps.icon')">
            <n-select v-model:value="categoryForm.icon" :options="categoryIconOptions" />
          </n-form-item>
          <n-form-item :label="t('portalApps.iconColor')">
            <div class="color-picker-row">
              <button
                v-for="c in PRESET_COLORS"
                :key="c"
                type="button"
                class="color-swatch"
                :class="{ active: categoryForm.color === c }"
                :style="{ backgroundColor: c }"
                @click="categoryForm.color = c"
              />
            </div>
          </n-form-item>
        </div>
        <div class="form-grid-2">
          <n-form-item :label="t('portalApps.displayOrder')">
            <n-input-number v-model:value="categoryForm.displayOrder" :min="0" style="width: 100%" />
          </n-form-item>
          <n-form-item :label="t('portalApps.status')">
            <n-switch v-model:value="categoryForm.status" checked-value="active" unchecked-value="disabled" />
          </n-form-item>
        </div>
        <n-form-item :label="t('portalApps.visibility')">
          <ScopeSelector v-model="categoryForm.visibility" />
        </n-form-item>
      </n-form>
      <template #footer>
        <n-space justify="end">
          <n-button @click="categoryModalOpen = false">取消</n-button>
          <n-button type="primary" :loading="savingCategory" @click="saveCategory">保存</n-button>
        </n-space>
      </template>
    </n-modal>

    <!-- 应用编辑抽屉 -->
    <n-drawer v-model:show="appDrawerOpen" :width="560" placement="right">
      <n-drawer-content :title="editingAppId ? t('portalApps.editApp') : t('portalApps.addApp')" closable>
        <n-form label-placement="top" @submit.prevent>
          <div class="form-grid-2">
            <n-form-item :label="t('portalApps.appName')" required>
              <n-input v-model:value="appForm.name" placeholder="如：制度问答助手、公文写作助手" maxlength="80" />
            </n-form-item>
            <n-form-item :label="t('portalApps.category')" required>
              <n-select
                v-model:value="appForm.categoryId"
                :options="categories.map((c) => ({ label: c.name, value: c.id }))"
                placeholder="选择分类"
              />
            </n-form-item>
          </div>

          <n-form-item :label="t('portalApps.description')">
            <n-input v-model:value="appForm.description" type="textarea" :rows="2" :placeholder="t('portalApps.descriptionPlaceholder')" maxlength="500" />
          </n-form-item>

          <n-form-item :label="t('portalApps.url')" required>
            <n-input v-model:value="appForm.url" :placeholder="t('portalApps.urlPlaceholder')" />
          </n-form-item>

          <div class="form-grid-2">
            <n-form-item :label="t('portalApps.openMode')">
              <n-select v-model:value="appForm.openMode" :options="openModeOptions" />
            </n-form-item>
            <n-form-item :label="t('portalApps.displayOrder')">
              <n-input-number v-model:value="appForm.displayOrder" :min="0" style="width: 100%" />
            </n-form-item>
          </div>

          <n-form-item :label="t('portalApps.icon')">
            <div class="icon-picker-grid">
              <button
                v-for="opt in PORTAL_ICONS"
                :key="opt.key"
                type="button"
                class="icon-pick-item"
                :class="{ active: appForm.icon === opt.key }"
                :title="opt.label"
                @click="appForm.icon = opt.key"
              >
                <n-icon size="20"><component :is="opt.component" /></n-icon>
              </button>
            </div>
          </n-form-item>
          <n-form-item :label="t('portalApps.customIconUrl')">
            <n-input v-model:value="appForm.iconUrl" placeholder="留空使用上方预设图标，或填写图片 URL" size="small" />
          </n-form-item>

          <n-form-item :label="t('portalApps.iconColor')">
            <div class="color-picker-row">
              <button
                v-for="c in PRESET_COLORS"
                :key="c"
                type="button"
                class="color-swatch"
                :class="{ active: appForm.iconColor === c }"
                :style="{ backgroundColor: c }"
                @click="appForm.iconColor = c"
              />
            </div>
          </n-form-item>

          <n-form-item :label="t('portalApps.tags')">
            <n-select v-model:value="appForm.tags" multiple filterable tag :options="[]" placeholder="输入标签后回车（可选）" />
          </n-form-item>

          <div class="form-grid-2">
            <n-form-item :label="t('portalApps.status')">
              <n-switch v-model:value="appForm.status" checked-value="active" unchecked-value="disabled" />
            </n-form-item>
          </div>

          <n-form-item :label="t('portalApps.visibility')">
            <ScopeSelector v-model="appForm.visibility" />
          </n-form-item>
        </n-form>

        <template #footer>
          <n-space justify="end">
            <n-button @click="appDrawerOpen = false">取消</n-button>
            <n-button type="primary" :loading="savingApp" @click="saveApp">保存</n-button>
          </n-space>
        </template>
      </n-drawer-content>
    </n-drawer>
  </div>
</template>

<style scoped>
.app-portal-page {
  display: flex;
  flex-direction: column;
  gap: 16px;
  height: calc(100vh - 92px);
  min-height: 0;
  padding: 12px;
  box-sizing: border-box;
  overflow-y: auto;
}

.metrics-row {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
  flex-shrink: 0;
}

.metric-card {
  border-radius: 12px;
  border: 1px solid #e6ebf5;
  background: #fff;
  box-shadow: 0 4px 12px rgba(29, 54, 110, 0.04);
}

.metric-main {
  display: flex;
  align-items: center;
  gap: 14px;
}

.metric-icon {
  display: flex;
  width: 48px;
  height: 48px;
  align-items: center;
  justify-content: center;
  border-radius: 12px;
  flex-shrink: 0;
}
.metric-blue { background: #eff6ff; color: #2563eb; }
.metric-green { background: #ecfdf5; color: #059669; }
.metric-purple { background: #f5f3ff; color: #7c3aed; }
.metric-amber { background: #fffbeb; color: #d97706; }

.metric-label {
  font-size: 13px;
  color: #64748b;
}
.metric-value {
  font-size: 26px;
  font-weight: 700;
  color: #0f172a;
  line-height: 1.2;
  margin-top: 2px;
}

.portal-body {
  display: grid;
  grid-template-columns: 268px minmax(0, 1fr);
  gap: 16px;
  align-items: start;
}

.category-panel,
.apps-panel {
  border-radius: 14px;
  border: 1px solid #e6ebf5;
  background: #fff;
  box-shadow: 0 6px 20px rgba(16, 38, 84, 0.05);
}

.panel-header,
.apps-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 14px;
}

.panel-title {
  font-size: 15px;
  font-weight: 700;
  color: #0f172a;
}

.toolbar-left,
.toolbar-right {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.category-list {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.category-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 9px 10px;
  border-radius: 10px;
  cursor: pointer;
  transition: background 0.15s ease;
  border: 1px solid transparent;
}
.category-item:hover {
  background: #f8fafc;
}
.category-item.active {
  background: #eff6ff;
  border-color: #dbeafe;
}
.category-item.disabled .cat-name {
  color: #94a3b8;
}

.cat-left {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}
.cat-info {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
}
.cat-name {
  font-size: 13px;
  font-weight: 500;
  color: #1e293b;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.category-item.active .cat-name {
  color: #1d4ed8;
  font-weight: 600;
}

.cat-actions {
  display: flex;
  align-items: center;
  gap: 2px;
  flex-shrink: 0;
}
.cat-count {
  font-size: 12px;
  color: #94a3b8;
  margin-right: 4px;
}
.cat-actions .n-button {
  opacity: 0.4;
}
.category-item:hover .cat-actions .n-button {
  opacity: 1;
}

.cat-empty {
  padding: 20px 0;
}
.app-empty {
  padding: 60px 0;
}

.app-card-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(230px, 1fr));
  gap: 12px;
  min-height: 180px;
}

.app-card {
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  padding: 16px;
  border: 1px solid #e2e8f0;
  border-radius: 12px;
  background: #ffffff;
  transition: all 0.18s ease;
}
.app-card:hover {
  border-color: #93c5fd;
  box-shadow: 0 8px 24px rgba(37, 99, 235, 0.08);
  transform: translateY(-1px);
}
.app-card.disabled {
  opacity: 0.68;
  background: #fafafa;
}

.app-card-top {
  display: flex;
  gap: 12px;
}

.app-icon-box {
  display: flex;
  width: 48px;
  height: 48px;
  align-items: center;
  justify-content: center;
  border-radius: 12px;
  flex-shrink: 0;
  overflow: hidden;
}
.app-icon-box img {
  width: 28px;
  height: 28px;
  object-fit: contain;
}

.app-head-text {
  min-width: 0;
  flex: 1;
}
.app-title-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}
.app-name {
  font-size: 14px;
  font-weight: 600;
  color: #0f172a;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.app-desc {
  margin-top: 5px;
  font-size: 12px;
  color: #64748b;
  line-height: 1.5;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  height: 36px;
}

.app-meta-row {
  margin-top: 12px;
  font-size: 12px;
  color: #94a3b8;
  display: flex;
  align-items: center;
  gap: 6px;
}
.scope-scoped {
  color: #d97706;
}

.app-card-footer {
  margin-top: 12px;
  padding-top: 10px;
  border-top: 1px solid #f1f5f9;
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.app-actions {
  display: flex;
  align-items: center;
  gap: 4px;
}

.form-grid-2 {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16px;
}

.color-picker-row {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  min-height: 34px;
}
.color-swatch {
  width: 24px;
  height: 24px;
  border-radius: 50%;
  border: 2px solid transparent;
  cursor: pointer;
  padding: 0;
}
.color-swatch.active {
  outline: 2px solid #1d4ed8;
  outline-offset: 2px;
}

.icon-picker-grid {
  display: grid;
  grid-template-columns: repeat(10, 1fr);
  gap: 6px;
  width: 100%;
}
.icon-pick-item {
  display: flex;
  align-items: center;
  justify-content: center;
  aspect-ratio: 1;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  background: #fff;
  color: #64748b;
  cursor: pointer;
}
.icon-pick-item.active {
  border-color: #2563eb;
  background: #eff6ff;
  color: #2563eb;
}

@media (max-width: 960px) {
  .metrics-row {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .portal-body {
    grid-template-columns: 1fr;
  }
}
</style>
