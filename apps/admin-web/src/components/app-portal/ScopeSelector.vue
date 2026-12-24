<script setup lang="ts">
import { computed, onMounted, ref } from 'vue';
import { NTreeSelect } from 'naive-ui';
import { fetchDepartmentTree, type DepartmentNode } from '@/api/directory';
import { listPositionRoles, type PositionRole } from '@/api/positionRoles';
import type { VisibilityScope } from '@/api/appPortal';
import { t } from '@/composables/i18n';

const props = defineProps<{
  modelValue: VisibilityScope;
}>();

const emit = defineEmits<{
  (event: 'update:modelValue', value: VisibilityScope): void;
}>();

const departments = ref<DepartmentNode[]>([]);
const roles = ref<PositionRole[]>([]);
const loadingMeta = ref(false);

function updateScope(patch: Partial<VisibilityScope>) {
  emit('update:modelValue', { ...props.modelValue, ...patch });
}

type DeptTreeOption = { key: string; label: string; children: DeptTreeOption[] };

const deptTreeData = computed(() => {
  const toTree = (nodes: DepartmentNode[]): DeptTreeOption[] =>
    nodes.map((n) => ({
      key: n.id,
      label: n.name,
      children: toTree(n.children || []),
    }));
  return toTree(departments.value);
});

const roleOptions = computed(() =>
  roles.value
    .filter((r) => r.status === 'active')
    .map((r) => ({ label: r.name, value: r.id })),
);

onMounted(async () => {
  loadingMeta.value = true;
  try {
    const [deptRes, roleRes] = await Promise.all([fetchDepartmentTree(), listPositionRoles()]);
    departments.value = deptRes || [];
    roles.value = roleRes || [];
  } finally {
    loadingMeta.value = false;
  }
});
</script>

<template>
  <div class="scope-selector">
    <n-radio-group
      :value="modelValue.scopeType"
      size="small"
      @update:value="(val: string | number) => updateScope({ scopeType: String(val) as VisibilityScope['scopeType'] })"
    >
      <n-radio-button value="all">{{ t('portalApps.visibilityAll') }}</n-radio-button>
      <n-radio-button value="scoped">{{ t('portalApps.visibilityScoped') }}</n-radio-button>
    </n-radio-group>

    <template v-if="modelValue.scopeType === 'scoped'">
      <div class="scope-fields">
        <div class="scope-field">
          <div class="scope-field-label">{{ t('portalApps.departments') }}</div>
          <n-tree-select
            :value="modelValue.departmentIds"
            multiple
            clearable
            checkable
            cascade
            :options="deptTreeData"
            :placeholder="t('portalApps.selectDepartments')"
            max-tag-count="responsive"
            @update:value="(val: string[]) => updateScope({ departmentIds: val || [] })"
          />
        </div>
        <div class="scope-field">
          <div class="scope-field-label">{{ t('portalApps.roles') }}</div>
          <n-select
            :value="modelValue.roleIds"
            multiple
            clearable
            filterable
            :options="roleOptions"
            :placeholder="t('portalApps.selectRoles')"
            max-tag-count="responsive"
            @update:value="(val: string[]) => updateScope({ roleIds: val || [] })"
          />
        </div>
      </div>
      <div class="scope-tip">{{ t('portalApps.scopeTip') }}</div>
    </template>
  </div>
</template>

<style scoped>
.scope-selector {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.scope-fields {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.scope-field-label {
  margin-bottom: 6px;
  font-size: 12px;
  font-weight: 500;
  color: #64748b;
}

.scope-tip {
  padding: 8px 10px;
  border-radius: 8px;
  background: #f8fafc;
  color: #64748b;
  font-size: 12px;
  line-height: 1.5;
}
</style>
