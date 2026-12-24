<script setup lang="ts">
import { computed } from 'vue'
import type { RegistrationDepartment } from '../../api/securityQuestions'

const props = defineProps<{
  modelValue: string
  departments: RegistrationDepartment[]
  disabled?: boolean
  loading?: boolean
  loadError?: string
  idPrefix?: string
}>()

const emit = defineEmits<{
  (event: 'update:modelValue', value: string): void
  (event: 'retry'): void
}>()

const selectId = computed(() => `${props.idPrefix || 'reg'}-department`)

const groups = computed(() => {
  const map = new Map<string, RegistrationDepartment[]>()
  for (const item of props.departments) {
    const key = item.branch || '其他部门'
    const rows = map.get(key)
    if (rows) rows.push(item)
    else map.set(key, [item])
  }
  return Array.from(map, ([label, items]) => ({ label, items }))
})

function optionLabel(item: RegistrationDepartment): string {
  const indent = '\u3000'.repeat(Math.max(0, item.depth - 1))
  return `${indent}${item.name}`
}

const selectedPath = computed(() => {
  const found = props.departments.find((item) => item.id === props.modelValue)
  return found ? found.path.join(' / ') : ''
})
</script>

<template>
  <div class="space-y-1.5">
    <label :for="selectId" class="block text-sm font-medium text-gray-700">
      所属部门 <span class="text-rose-500">*</span>
    </label>
    <select
      :id="selectId"
      :value="modelValue"
      :disabled="disabled || loading"
      class="w-full rounded-xl border border-gray-300 bg-white px-3.5 py-2.5 text-sm text-gray-900 outline-none focus:border-transparent focus:ring-2 focus:ring-[#0066cc] disabled:opacity-60"
      @change="emit('update:modelValue', ($event.target as HTMLSelectElement).value)"
    >
      <option value="" disabled>{{ loading ? '部门加载中…' : '请选择所属部门' }}</option>
      <optgroup v-for="group in groups" :key="group.label" :label="group.label">
        <option v-for="item in group.items" :key="item.id" :value="item.id">{{ optionLabel(item) }}</option>
      </optgroup>
    </select>
    <p v-if="selectedPath" class="text-xs leading-relaxed text-slate-500">已选：{{ selectedPath }}</p>
    <p v-if="loadError" class="flex items-center justify-between gap-2 rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-700">
      <span>{{ loadError }}</span>
      <button type="button" class="shrink-0 font-medium text-[#0066cc]" :disabled="loading" @click="emit('retry')">重试</button>
    </p>
  </div>
</template>

<style scoped>
select {
  appearance: auto;
}
</style>
