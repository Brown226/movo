<script setup lang="ts">
const props = withDefaults(defineProps<{
  openInbox?: () => unknown
  compact?: boolean
}>(), {
  openInbox: undefined,
  compact: true,
})

function handleClick() {
  if (typeof props.openInbox === 'function') {
    void props.openInbox()
  } else if (typeof window !== 'undefined') {
    window.location.hash = '#/inbox'
  }
}
</script>

<template>
  <button type="button" class="eng-sidebar-entry" @click="handleClick" title="本机工程软件连接、运行环境与工程脚本库">
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
      <rect x="3" y="3" width="7" height="7" rx="1.5" />
      <rect x="14" y="3" width="7" height="7" rx="1.5" />
      <rect x="3" y="14" width="7" height="7" rx="1.5" />
      <path d="M17.5 14v7M14 17.5h7" />
    </svg>
    <span>工程工作台</span>
  </button>
</template>

<style scoped>
.eng-sidebar-entry {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  margin: 2px 0 6px;
  padding: 7px 12px;
  border: 1px solid rgba(59, 130, 246, 0.35);
  border-radius: 8px;
  background: rgba(59, 130, 246, 0.08);
  color: #2563eb;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  transition: background 0.15s ease, border-color 0.15s ease;
}
.eng-sidebar-entry:hover {
  background: rgba(59, 130, 246, 0.16);
  border-color: rgba(59, 130, 246, 0.55);
}
</style>
