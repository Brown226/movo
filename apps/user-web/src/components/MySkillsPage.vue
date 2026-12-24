<template>
  <div class="page-stack skills-page resource-page" :class="{ 'is-embedded': embedded }" @dragover.prevent @drop.prevent="handlePageDrop">
    <header class="resource-header">
      <div v-if="!embedded">
        <h1 class="resource-title">{{ t('resource.skills.title') }}</h1>
        <p class="resource-subtitle">{{ t('resource.skills.subtitle') }}</p>
      </div>
      <div v-if="activeView === 'mine'" class="resource-header-actions">
        <n-button secondary @click="installVisible = true">{{ t('skills.install_zip') }}</n-button>
        <n-button type="primary" @click="openCreateModal">
          <template #icon>
            <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <path d="M5 12h14" />
              <path d="M12 5v14" />
            </svg>
          </template>
          {{ t('skills.btn_create') }}
        </n-button>
      </div>
    </header>

    <n-card class="list-card shell-card" content-class="skills-list-content" :bordered="false" size="large">
      <SkillViewTabs v-model="activeView" :pending-count="pendingShareCount" />
      <div v-if="activeView === 'mine'" class="list-filter-row">
        <div class="filter-toolbar">
          <n-space align="center" :size="10" class="filter-left">
            <n-input v-model:value="filters.keyword" clearable :placeholder="t('skills.search_placeholder')" class="keyword-input" />
            <n-select v-model:value="filters.type" clearable :options="typeOptions" :placeholder="t('ui.type')" style="width: 160px" />
          </n-space>
          <n-space :size="10" class="filter-right">
            <n-button quaternary circle :title="t('ui.refresh')" :aria-label="t('ui.refresh')" @click="loadRows()">
              <template #icon>
                <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                  <path d="M21 12a9 9 0 0 0-9-9 9.75 9.75 0 0 0-6.74 2.74L3 8" />
                  <path d="M3 3v5h5" />
                  <path d="M3 12a9 9 0 0 0 9 9 9.75 9.75 0 0 0 6.74-2.74L21 16" />
                  <path d="M16 16h5v5" />
                </svg>
              </template>
            </n-button>
          </n-space>
        </div>
      </div>

      <div class="list-body">
        <n-spin v-if="activeView === 'mine'" :show="loading">
          <div v-if="filteredRows.length" class="resource-list">
            <article
              v-for="row in filteredRows"
              :key="row.id"
              class="resource-row"
              :class="{ 'is-disabled': !row.enabled }"
              role="button"
              tabindex="0"
              @click="openSkill(row)"
              @keydown.enter.prevent="openSkill(row)"
            >
              <div class="resource-row-icon" aria-hidden="true">
                <svg v-if="row.type === 'writing_style'" viewBox="0 0 24 24"><path d="M12 20h9" /><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4 12.5-12.5z" /></svg>
                <svg v-else-if="row.type === 'workflow'" viewBox="0 0 24 24"><circle cx="6" cy="6" r="2.5" /><circle cx="18" cy="18" r="2.5" /><path d="M6 8.5V14a4 4 0 0 0 4 4h5.5M18 15.5V10a4 4 0 0 0-4-4H8.5" /></svg>
                <svg v-else viewBox="0 0 24 24"><path d="M12 3l8 4.5v9L12 21l-8-4.5v-9L12 3z" /><path d="M12 12l8-4.5M12 12v9M12 12L4 7.5" /></svg>
              </div>

              <div class="resource-row-main">
                <div class="resource-row-title">
                  <span class="truncate">{{ row.name }}</span>
                  <span class="resource-row-kind">{{ typeText(row.type) }}</span>
                  <span v-if="row.lifecycle?.authoringMode === 'platform'" class="resource-row-kind">
                    {{ row.lifecycle.publicationStatus === 'draft' ? t('skills.publish.draft') : row.lifecycle.hasUnpublishedChanges ? t('skills.publish.changed') : `v${row.lifecycle.publishedVersion}` }}
                  </span>
                  <span v-else-if="row.package?.version" class="resource-row-kind">v{{ row.package.version }}</span>
                </div>
                <div class="resource-row-desc">{{ row.description || t('skills.no_desc') }}</div>
              </div>

              <div class="resource-row-meta" @click.stop>
                <SkillEnvironmentBadge v-if="row.environmentStatus" :status="row.environmentStatus" :busy="Boolean(retryingById[row.id])" @retry="retryEnvironment(row)" />
                <span v-else class="resource-row-time">{{ formatAppDateTime(row.updatedAt || row.createdAt, t('skills.just_created')) }}</span>
              </div>

              <div class="resource-row-actions" @click.stop>
                <span
                  class="inline-flex items-center"
                  :data-blocked="isEnvironmentBlocked(row)"
                  @click="isEnvironmentBlocked(row) && explainEnvironmentBlock(row)"
                >
                  <n-switch
                    size="small"
                    :value="row.enabled"
                    :loading="Boolean(switchingById[row.id])"
                    :disabled="!row.enabled && Boolean(row.environmentStatus) && row.environmentStatus !== 'ready'"
                    @update:value="handleEnabledUpdate(row, $event)"
                  />
                </span>
                <n-dropdown trigger="click" placement="bottom-end" :options="skillMenu(row)" @select="(key: string) => onSkillMenu(key, row)">
                  <n-button quaternary circle size="small" class="resource-more-btn" :aria-label="t('resource.more')" :title="t('resource.more')">
                    <svg viewBox="0 0 16 16" fill="currentColor" aria-hidden="true" width="16" height="16"><circle cx="3.5" cy="8" r="1.25" /><circle cx="8" cy="8" r="1.25" /><circle cx="12.5" cy="8" r="1.25" /></svg>
                  </n-button>
                </n-dropdown>
              </div>
            </article>
          </div>

          <div v-else class="empty-shell">
            <div class="empty-icon">
              <svg viewBox="0 0 24 24" aria-hidden="true">
                <path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8L12 3z" />
                <path d="M18.5 16.5l.8 2.2 2.2.8-2.2.8-.8 2.2-.8-2.2-2.2-.8 2.2-.8.8-2.2z" />
              </svg>
            </div>
            <div class="empty-title">{{ t('skills.no_skills') }}</div>
            <div class="empty-desc">{{ t('skills.empty_hint') }}</div>
          </div>
        </n-spin>
        <SharedWithMePanel
          v-else
          :active="activeView === 'shared'"
          :scope-key="`${mainId}:${userId || ''}`"
          @count-change="handlePendingShareCount"
          @installed="handleReceivedInstalled"
        />
      </div>
    </n-card>
  </div>

  <n-modal v-model:show="createVisible" preset="card" :title="t('skills.btn_create')" style="width: 640px">
    <n-form ref="createFormRef" :model="createForm" :rules="createRules" label-placement="left" label-width="92">
      <n-form-item :label="t('app.skill_form.skill_name')" path="name">
        <n-input v-model:value="createForm.name" maxlength="120" :placeholder="t('app.skill_form.skill_name_placeholder')" />
      </n-form-item>
      <n-form-item :label="t('app.skill_form.short_summary')" path="description">
        <n-input v-model:value="createForm.description" type="textarea" :rows="3" :placeholder="t('app.skill_form.short_summary_placeholder')" />
      </n-form-item>
      <n-form-item :label="t('app.skill_form.applicable_scenarios')" path="scenario">
        <n-input v-model:value="createForm.scenario" type="textarea" :rows="3" :placeholder="t('app.skill_form.scenario_placeholder')" />
      </n-form-item>
      <n-form-item :label="t('ui.type')" path="type">
        <n-radio-group v-model:value="createForm.type">
          <n-space>
            <n-radio value="writing_style">{{ t('skills.type.style') }}</n-radio>
            <n-radio value="workflow">{{ t('skills.type.workflow') }}</n-radio>
          </n-space>
        </n-radio-group>
      </n-form-item>
    </n-form>

    <template #footer>
      <n-space justify="end">
        <n-button @click="createVisible = false">{{ t('ui.cancel') }}</n-button>
        <n-button type="primary" :loading="creating" @click="submitCreate">{{ t('ui.create') }}</n-button>
      </n-space>
    </template>
  </n-modal>

  <SkillZipInstaller v-model:show="installVisible" @installed="handleInstalled" />

  <SkillShareDialog v-model:show="shareVisible" :skill="sharingSkill" @shared="loadRows" />
  <n-modal v-model:show="feedbackVisible" preset="card" :title="feedbackSkill?.name || t('skills.feedback.title')" style="width:680px">
    <SkillFeedbackDialog v-if="feedbackSkill" :skill="feedbackSkill" @read="handleFeedbackRead" @changed="handleFeedbackRead" />
  </n-modal>
  <SkillShareInstallDialog
    :show="Boolean(incomingShareToken)"
    :token="incomingShareToken"
    :logged-in="Boolean(userId)"
    @close="clearIncomingShare"
    @login="emit('login')"
    @installed="handleInstalled"
  />

  <n-modal
    v-model:show="detailsVisible"
    preset="card"
    class="skill-details-modal"
    :title="selectedPackage?.name || 'Skill'"
    style="width: 620px"
    @after-leave="selectedPackage = null"
  >
    <SkillPackageDetails v-if="selectedPackage" :skill="selectedPackage" />
  </n-modal>

  <n-modal v-model:show="editVisible" preset="card" :title="t('skills.edit_title')" style="width: 640px">
    <n-form ref="editFormRef" :model="editForm" :rules="editRules" label-placement="left" label-width="92">
      <n-form-item :label="t('app.skill_form.skill_name')" path="name">
        <n-input v-model:value="editForm.name" maxlength="120" :placeholder="t('app.skill_form.skill_name_placeholder')" />
      </n-form-item>
      <n-form-item :label="t('app.skill_form.short_summary')" path="description">
        <n-input v-model:value="editForm.description" type="textarea" :rows="3" :placeholder="t('app.skill_form.short_summary_placeholder')" />
      </n-form-item>
      <n-form-item :label="t('app.skill_form.applicable_scenarios')" path="scenario">
        <n-input v-model:value="editForm.scenario" type="textarea" :rows="3" :placeholder="t('app.skill_form.scenario_placeholder')" />
      </n-form-item>
      <n-form-item :label="t('ui.type')">
        <div class="edit-type-value">{{ typeText(editForm.type) }}{{ t('skills.immutable_after_create') }}</div>
      </n-form-item>
    </n-form>

    <template #footer>
      <n-space justify="end">
        <n-button @click="editVisible = false">{{ t('ui.cancel') }}</n-button>
        <n-button type="primary" :loading="updating" @click="submitEdit">{{ t('ui.save') }}</n-button>
      </n-space>
    </template>
  </n-modal>

  <n-modal
    v-model:show="deleteConfirmVisible"
    preset="dialog"
    type="warning"
    :title="t('skills.delete_skill')"
    :positive-text="t('ui.delete')"
    :negative-text="t('ui.cancel')"
    :positive-button-props="{ type: 'error', loading: deleting }"
    @positive-click="confirmDelete"
  >
    {{ t('skills.delete_confirm_desc', { name: pendingDeleteRow?.name || 'Skill' }) }}
  </n-modal>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue';
import {
  NButton,
  NCard,
  NDropdown,
  NForm,
  NFormItem,
  NIcon,
  NInput,
  NModal,
  NRadio,
  NRadioGroup,
  NSelect,
  NSpace,
  NSpin,
  NSwitch,
  useMessage,
  type FormInst,
  type FormRules,
} from 'naive-ui';
import { createSkill, deleteSkill, fetchSkills, retrySkillDependency, setSkillEnabled, updateSkill, type SkillItem, type SkillPayload, type SkillType } from '../api/skills';
import { t } from '../composables/i18n';
import { formatAppDateTime, parseAppDate } from '../composables/appTimezone';
import SkillZipInstaller from './skills/SkillZipInstaller.vue';
import SkillEnvironmentBadge from './skills/SkillEnvironmentBadge.vue';
import SkillPackageDetails from './skills/SkillPackageDetails.vue';
import SkillShareDialog from './skills/SkillShareDialog.vue';
import SkillShareInstallDialog from './skills/SkillShareInstallDialog.vue';
import SharedWithMePanel from './skills/SharedWithMePanel.vue';
import SkillViewTabs from './skills/SkillViewTabs.vue';
import SkillFeedbackDialog from './skills/SkillFeedbackDialog.vue';
import { skillActionErrorMessage } from './skills/skillActionErrors';
import { openSkillZipInstaller } from '../composables/skillZipInstallBridge';

const props = defineProps<{
  userId: string | null
  mainId: string
  pendingShareCount: number
  pendingFeedbackCount: number
  embedded?: boolean
}>();

const emit = defineEmits<{
  configure: [skill: SkillItem]
  login: []
  'share-count-change': [count: number]
}>();

const message = useMessage();

const loading = ref(false);
const creating = ref(false);
const updating = ref(false);
const deleting = ref(false);
const rows = ref<SkillItem[]>([]);
const switchingById = ref<Record<string, boolean>>({});
const installVisible = ref(false);
const detailsVisible = ref(false);
const selectedPackage = ref<SkillItem | null>(null);
const shareVisible = ref(false);
const sharingSkill = ref<SkillItem | null>(null);
const feedbackVisible = ref(false);
const feedbackSkill = ref<SkillItem | null>(null);
const incomingShareToken = ref(
  typeof window === 'undefined' ? '' : new URL(window.location.href).searchParams.get('share') || '',
);
const activeView = ref<'mine' | 'shared'>('mine');

function handlePendingShareCount(count: number) {
  emit('share-count-change', count);
}

const createVisible = ref(false);
const createFormRef = ref<FormInst | null>(null);
const createForm = ref<SkillPayload>({
  name: '',
  description: '',
  scenario: '',
  type: 'writing_style',
  config: {},
  enabled: false,
});
const editVisible = ref(false);
const editFormRef = ref<FormInst | null>(null);
const editForm = ref<{
  id: string;
  name: string;
  description: string;
  scenario: string;
  type: SkillType;
  config: Record<string, any>;
  enabled: boolean;
}>({
  id: '',
  name: '',
  description: '',
  scenario: '',
  type: 'writing_style',
  config: {},
  enabled: true,
});
const deleteConfirmVisible = ref(false);
const pendingDeleteRow = ref<SkillItem | null>(null);

const filters = ref({
  keyword: '',
  type: null as SkillType | null,
});

const typeOptions = computed(() => [
  { label: t('skills.type.style'), value: 'writing_style' },
  { label: t('skills.type.workflow'), value: 'workflow' },
  { label: t('skills.type.ordinary'), value: 'ordinary' },
  { label: t('skills.type.expert_package'), value: 'expert_package' },
]);

const createRules = computed<FormRules>(() => ({
  name: [
    { required: true, message: t('app.skill_form.skill_name_placeholder'), trigger: ['input', 'blur'] },
    { min: 1, max: 120, message: t('skills.name_length'), trigger: ['input', 'blur'] },
  ],
  type: [{ required: true, message: t('skills.select_type'), trigger: 'change' }],
}));

const editRules = computed<FormRules>(() => ({
  name: [
    { required: true, message: t('app.skill_form.skill_name_placeholder'), trigger: ['input', 'blur'] },
    { min: 1, max: 120, message: t('skills.name_length'), trigger: ['input', 'blur'] },
  ],
}));

const filteredRows = computed(() => {
  const keyword = filters.value.keyword.trim().toLowerCase();
  return rows.value.filter((row) => {
    const keywordHit = !keyword
      || row.name.toLowerCase().includes(keyword)
      || row.description.toLowerCase().includes(keyword)
      || row.scenario.toLowerCase().includes(keyword);
    const typeHit = !filters.value.type || row.type === filters.value.type;
    return keywordHit && typeHit;
  });
});

function typeText(type: SkillType): string {
  if (type === 'workflow') return t('skills.type.workflow');
  if (type === 'expert_package') return t('skills.type.expert_package');
  return type === 'ordinary' ? t('skills.type.ordinary') : t('skills.type.style');
}

function resetCreateForm() {
  createForm.value = {
    name: '',
    description: '',
    scenario: '',
    type: 'writing_style',
    config: {},
    enabled: false,
  };
}

function openCreateModal() {
  resetCreateForm();
  createVisible.value = true;
}

function openEditModal(row: SkillItem) {
  editForm.value = {
    id: row.id,
    name: row.name,
    description: row.description,
    scenario: row.scenario,
    type: row.type,
    config: row.config || {},
    enabled: row.enabled !== false,
  };
  editVisible.value = true;
}

function goToConfig(skillId: string) {
  const row = rows.value.find((item) => item.id === skillId);
  if (row) emit('configure', row);
}

function openSkill(row: SkillItem) {
  if (row.type !== 'ordinary' && row.type !== 'expert_package') return goToConfig(row.id);
  selectedPackage.value = row;
  detailsVisible.value = true;
}

function openShare(row: SkillItem) {
  sharingSkill.value = row;
  shareVisible.value = true;
}
function openFeedback(row: SkillItem) { feedbackSkill.value = row; feedbackVisible.value = true; }
async function handleFeedbackRead() {
  emit('share-count-change', props.pendingShareCount)
  await loadRows()
  if (feedbackSkill.value) feedbackSkill.value = rows.value.find(row => row.id === feedbackSkill.value?.id) || feedbackSkill.value
}

function clearIncomingShare() {
  incomingShareToken.value = '';
  if (typeof window === 'undefined') return;
  const url = new URL(window.location.href);
  url.searchParams.delete('share');
  window.history.replaceState({}, '', `${url.pathname}${url.search}${url.hash}`);
}

async function handleInstalled() {
  await loadRows();
}

async function handleReceivedInstalled() {
  await loadRows();
}

function handlePageDrop(event: DragEvent) {
  const file = event.dataTransfer?.files?.[0];
  if (file?.name.toLowerCase().endsWith('.zip')) openSkillZipInstaller(file);
}

function askDelete(row: SkillItem) {
  pendingDeleteRow.value = row;
  deleteConfirmVisible.value = true;
}

async function loadRows(options: { silent?: boolean } = {}) {
  if (!props.userId) {
    rows.value = [];
    return;
  }
  if (!options.silent) loading.value = true;
  try {
    const data = await fetchSkills(props.userId, props.mainId);
    rows.value = data.sort((a, b) => {
      const timeA = parseAppDate(a.createdAt || (a as any).created_at)?.getTime() || 0;
      const timeB = parseAppDate(b.createdAt || (b as any).created_at)?.getTime() || 0;
      if (timeA !== timeB) {
        return timeB - timeA;
      }
      return a.id.localeCompare(b.id);
    });
  } catch (error: any) {
    message.error(error?.response?.data?.detail || t('skills.msg_loading_failed'));
  } finally {
    if (!options.silent) loading.value = false;
    switchingById.value = {};
  }
}

const retryingById = ref<Record<string, boolean>>({});
let environmentTimer: ReturnType<typeof setInterval> | null = null;
async function retryEnvironment(row: SkillItem) {
  retryingById.value = { ...retryingById.value, [row.id]: true };
  try {
    const result = await retrySkillDependency(row.id);
    if (result.status !== 'preparing' && result.status !== 'ready') {
      message.error(t('skillDeps.retryNotStarted'));
      return;
    }
    rows.value = rows.value.map(item => item.id === row.id ? { ...item, environmentStatus: result.status as SkillItem['environmentStatus'] } : item);
    message[result.status === 'ready' ? 'success' : 'info'](t(result.status === 'ready' ? 'skillDeps.ready' : 'skillDeps.retryStarted'));
  } catch { message.error(t('skillDeps.unavailable')); }
  finally { const next = { ...retryingById.value }; delete next[row.id]; retryingById.value = next; }
}

async function submitCreate() {
  await createFormRef.value?.validate();
  if (!props.userId) {
    message.warning(t('skills.msg_login_first'));
    return;
  }
  creating.value = true;
  try {
    await createSkill(props.userId, props.mainId, createForm.value);
    message.success(t('skills.msg_create_disabled_success'));
    createVisible.value = false;
    await loadRows();
  } catch (error: any) {
    message.error(error?.response?.data?.detail || t('skills.msg_create_failed'));
  } finally {
    creating.value = false;
  }
}

async function submitEdit() {
  await editFormRef.value?.validate();
  if (!editForm.value.id || !props.userId) return;
  updating.value = true;
  try {
    await updateSkill(editForm.value.id, props.userId, props.mainId, {
      name: editForm.value.name,
      description: editForm.value.description,
      scenario: editForm.value.scenario,
      type: editForm.value.type,
      config: editForm.value.config || {},
      enabled: editForm.value.enabled,
    });
    message.success(t('skills.msg_update_success'));
    editVisible.value = false;
    await loadRows();
  } catch (error: any) {
    message.error(error?.response?.data?.detail || t('skills.msg_update_failed'));
  } finally {
    updating.value = false;
  }
}

async function confirmDelete() {
  if (!pendingDeleteRow.value || !props.userId) return false;
  deleting.value = true;
  try {
    await deleteSkill(pendingDeleteRow.value.id, props.userId, props.mainId);
    message.success(t('skills.msg_delete_success'));
    deleteConfirmVisible.value = false;
    pendingDeleteRow.value = null;
    await loadRows();
  } catch (error: any) {
    message.error(error?.response?.data?.detail || t('skills.msg_delete_failed'));
    return false;
  } finally {
    deleting.value = false;
  }
  return true;
}

async function toggleEnabled(row: SkillItem, enabled: boolean) {
  if (row.enabled === enabled || switchingById.value[row.id] || !props.userId) return;
  if (enabled && row.lifecycle?.publicationStatus === 'draft' && !row.lifecycle.publishedVersion) {
    message.warning(t('skills.error.skill_publish_required'));
    return;
  }
  switchingById.value = { ...switchingById.value, [row.id]: true };
  try {
    const updated = await setSkillEnabled(row.id, props.userId, props.mainId, enabled);
    rows.value = rows.value.map((item) => (item.id === row.id ? { ...updated, environmentStatus: updated.environmentStatus ?? item.environmentStatus } : item));
    message.success(enabled ? t('skills.msg_enabled_success') : t('skills.msg_disabled_success'));
  } catch (error: any) {
    message.error(skillActionErrorMessage(
      error,
      enabled ? 'skills.msg_enable_failed' : 'skills.msg_disable_failed',
    ));
  } finally {
    const pending = { ...switchingById.value };
    delete pending[row.id];
    switchingById.value = pending;
  }
}

function handleEnabledUpdate(row: SkillItem, value: boolean) {
  void toggleEnabled(row, value);
}

function isEnvironmentBlocked(row: SkillItem): boolean {
  return !row.enabled && Boolean(row.environmentStatus) && row.environmentStatus !== 'ready';
}

function explainEnvironmentBlock(row: SkillItem) {
  if (isEnvironmentBlocked(row)) message.warning(t(row.environmentStatus === 'preparing' ? 'skillDeps.enableBlocked.preparing' : 'skillDeps.enableBlocked.retry'));
}

function skillMenu(row: SkillItem) {
  const items: Array<{ label: string; key: string; props?: Record<string, string> }> = [
    { label: t('resource.open'), key: 'open' },
  ];
  if (row.type === 'writing_style' || row.type === 'workflow') {
    items.push({ label: t('skills.edit_info'), key: 'edit' });
  }
  if (!(row.lifecycle?.authoringMode === 'platform' && !row.lifecycle.publishedVersion)) {
    items.push({ label: t('skills.share.action'), key: 'share' });
  }
  if (row.feedback?.channels?.length) {
    items.push({ label: row.feedback.unreadCount ? `${t('skills.feedback.title')} (${row.feedback.unreadCount})` : t('skills.feedback.title'), key: 'feedback' });
  }
  items.push({ label: t('skills.delete_skill'), key: 'delete', props: { style: 'color: #dc2626' } });
  return items;
}

function onSkillMenu(key: string, row: SkillItem) {
  if (key === 'open') openSkill(row);
  else if (key === 'edit') openEditModal(row);
  else if (key === 'share') openShare(row);
  else if (key === 'feedback') openFeedback(row);
  else if (key === 'delete') askDelete(row);
}

onMounted(() => { void loadRows(); environmentTimer = setInterval(() => {
  if (rows.value.some(row => row.environmentStatus === 'preparing')) void loadRows({ silent: true });
}, 3000); });
onBeforeUnmount(() => { if (environmentTimer) clearInterval(environmentTimer); });
watch(() => [props.userId, props.mainId], () => {
  void loadRows();
});
watch(() => props.pendingFeedbackCount, (next, previous) => {
  if (next === previous) return;
  void loadRows({ silent: true });
});
</script>

<style scoped>
.skills-page {
  height: 100%;
  min-height: 0;
  overflow: hidden;
  display: flex;
  flex-direction: column;
  gap: 16px;
  background: #f6f8fc;
  padding: 12px;
}

:global(.skill-details-modal),
:global(.skill-details-modal *) {
  -webkit-app-region: no-drag;
}

.shell-card {
  border-radius: 14px;
  border: 1px solid #e6ebf5;
  background: #fff;
  box-shadow: 0 6px 20px rgba(16, 38, 84, 0.05);
}

.metric-card,
.list-card {
  border-radius: 8px;
}

.list-card {
  width: 100%;
  margin: 0;
  flex: 1;
  min-height: 0;
  overflow: hidden;
}

.list-card :deep(.skills-list-content) {
  min-height: 0;
  display: flex;
  flex-direction: column;
}

.filter-toolbar {
  align-items: center;
  display: flex;
  justify-content: space-between;
  gap: 14px;
}

.filter-left {
  flex-wrap: wrap;
}

.keyword-input {
  width: 360px;
}

.filter-right {
  flex-wrap: wrap;
}

.list-filter-row {
  flex-shrink: 0;
  padding: 0 44px 12px;
  margin: 0 -44px 12px;
  border-bottom: 1px solid #edf1f7;
}

.list-body {
  flex: 1;
  min-height: 0;
  overflow: auto;
}

.edit-type-value {
  color: #738096;
  font-size: 13px;
}
@media (max-height: 600px), (max-width: 768px) {
  .skills-page {
    overflow-y: auto;
  }

  .list-card {
    flex: 0 0 auto;
  }

  .list-body {
    overflow: visible;
  }
}

@media (max-width: 768px) {

  .filter-toolbar {
    flex-direction: column;
    align-items: stretch;
  }

  .keyword-input {
    width: 100%;
  }
}

</style>
