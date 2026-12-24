<script setup lang="ts">
import { ref } from 'vue'
import { t } from '../../composables/i18n'

withDefaults(defineProps<{ src: string; alt?: string }>(), { alt: '' })
const failed = ref(false)
</script>

<template>
  <img
    v-if="!failed"
    :src="src"
    :alt="alt"
    role="button"
    tabindex="0"
    loading="lazy"
    @error="failed = true"
  />
  <span v-else class="assistant-image-fallback" role="img" :aria-label="alt || t('chat.image_load_failed')">
    <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="3"/><circle cx="8.5" cy="8.5" r="1.5"/><path d="m21 15-5-5L5 21"/><path d="m2 2 20 20"/></svg>
    <span>{{ t('chat.image_load_failed') }}<template v-if="alt"> · {{ alt }}</template></span>
  </span>
</template>
