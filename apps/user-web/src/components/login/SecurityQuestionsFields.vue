<script setup lang="ts">
import {
  CUSTOM_QUESTION_VALUE,
  PRESET_SECURITY_QUESTIONS,
  type SecurityFormState,
} from '../../utils/securityQuestions'

const props = defineProps<{
  modelValue: SecurityFormState
  disabled?: boolean
  idPrefix?: string
}>()

const emit = defineEmits<{
  (event: 'update:modelValue', value: SecurityFormState): void
}>()

function update(patch: Partial<SecurityFormState>) {
  emit('update:modelValue', { ...props.modelValue, ...patch })
}

const prefix = props.idPrefix || 'security-q'
</script>

<template>
  <div class="sec-fields space-y-4 rounded-xl border border-slate-200 bg-slate-50/70 p-3.5">
    <div class="flex items-center justify-between">
      <span class="text-sm font-semibold text-slate-800">密保问题（用于找回密码） <span class="text-rose-500">*</span></span>
      <span class="text-xs text-slate-500">必填</span>
    </div>

    <!-- 问题 1 -->
    <div class="space-y-2">
      <label :for="`${prefix}-q1`" class="block text-xs font-medium text-slate-600">密保问题 1 <span class="text-rose-500">*</span></label>
      <select
        :id="`${prefix}-q1`"
        :value="modelValue.q1"
        :disabled="disabled"
        class="sec-input w-full rounded-lg border border-slate-300 bg-white px-3 py-2.5 text-sm text-slate-900 outline-none focus:border-[#0066cc] focus:ring-2 focus:ring-[#0066cc]/20 disabled:opacity-60"
        @change="update({ q1: ($event.target as HTMLSelectElement).value })"
      >
        <option
          v-for="preset in PRESET_SECURITY_QUESTIONS.filter(p => p !== modelValue.q2 || modelValue.q1 === p)"
          :key="preset"
          :value="preset"
        >{{ preset }}</option>
        <option :value="CUSTOM_QUESTION_VALUE">自定义密保问题…</option>
      </select>
      <input
        v-if="modelValue.q1 === CUSTOM_QUESTION_VALUE"
        :value="modelValue.customQ1"
        type="text"
        maxlength="64"
        placeholder="请输入自定义密保问题（2–64 字）"
        :disabled="disabled"
        class="sec-input w-full rounded-lg border border-slate-300 bg-white px-3 py-2.5 text-sm text-slate-900 outline-none focus:border-[#0066cc]"
        @input="update({ customQ1: ($event.target as HTMLInputElement).value })"
      />
      <input
        :value="modelValue.a1"
        type="text"
        autocomplete="off"
        maxlength="64"
        placeholder="请输入密保答案 1（2–64 字）"
        aria-label="密保答案 1"
        :disabled="disabled"
        class="sec-input w-full rounded-lg border border-slate-300 bg-white px-3 py-2.5 text-sm text-slate-900 outline-none focus:border-[#0066cc]"
        @input="update({ a1: ($event.target as HTMLInputElement).value })"
      />
    </div>

    <!-- 问题 2 -->
    <div class="space-y-2">
      <label :for="`${prefix}-q2`" class="block text-xs font-medium text-slate-600">密保问题 2 <span class="text-rose-500">*</span></label>
      <select
        :id="`${prefix}-q2`"
        :value="modelValue.q2"
        :disabled="disabled"
        class="sec-input w-full rounded-lg border border-slate-300 bg-white px-3 py-2.5 text-sm text-slate-900 outline-none focus:border-[#0066cc] focus:ring-2 focus:ring-[#0066cc]/20 disabled:opacity-60"
        @change="update({ q2: ($event.target as HTMLSelectElement).value })"
      >
        <option
          v-for="preset in PRESET_SECURITY_QUESTIONS.filter(p => p !== modelValue.q1 || modelValue.q2 === p)"
          :key="preset"
          :value="preset"
        >{{ preset }}</option>
        <option :value="CUSTOM_QUESTION_VALUE">自定义密保问题…</option>
      </select>
      <input
        v-if="modelValue.q2 === CUSTOM_QUESTION_VALUE"
        :value="modelValue.customQ2"
        type="text"
        maxlength="64"
        placeholder="请输入自定义密保问题（2–64 字）"
        :disabled="disabled"
        class="sec-input w-full rounded-lg border border-slate-300 bg-white px-3 py-2.5 text-sm text-slate-900 outline-none focus:border-[#0066cc]"
        @input="update({ customQ2: ($event.target as HTMLInputElement).value })"
      />
      <input
        :value="modelValue.a2"
        type="text"
        autocomplete="off"
        maxlength="64"
        placeholder="请输入密保答案 2（2–64 字）"
        aria-label="密保答案 2"
        :disabled="disabled"
        class="sec-input w-full rounded-lg border border-slate-300 bg-white px-3 py-2.5 text-sm text-slate-900 outline-none focus:border-[#0066cc]"
        @input="update({ a2: ($event.target as HTMLInputElement).value })"
      />
    </div>

    <p class="text-xs leading-relaxed text-slate-500">
      请牢记密保答案（答案不区分大小写，不会明文保存）。忘记密码时可在登录页通过回答这 2 个问题自助重置。
    </p>
  </div>
</template>

<style scoped>
.sec-input {
  background-color: #ffffff !important;
  color: #0f172a !important;
  border-color: #cbd5e1 !important;
}
</style>
