<script setup lang="ts">
import { computed } from 'vue';
import { t } from '@/composables/i18n';

const props = defineProps<{ items: { hour: number; opens: number }[] }>();

const W = 720;
const H = 210;
const PAD = { left: 36, right: 12, top: 18, bottom: 32 };
const maxValue = computed(() => Math.max(5, ...props.items.map(i => i.opens)));
</script>

<template>
  <svg :viewBox="`0 0 ${W} ${H}`" class="chart-svg" role="img" :aria-label="t('portalAnalytics.hourlyTitle')">
    <g v-for="g in [0, 0.5, 1]" :key="g">
      <line
        :x1="PAD.left" :x2="W - PAD.right"
        :y1="H - PAD.bottom - (H - PAD.top - PAD.bottom) * g"
        :y2="H - PAD.bottom - (H - PAD.top - PAD.bottom) * g"
        stroke="#e2e8f0" stroke-dasharray="3 3"
      />
    </g>
    <g v-for="(item, i) in items" :key="item.hour">
      <rect
        :x="PAD.left + i * ((W - PAD.left - PAD.right) / 24) + 3"
        :width="Math.max(2, (W - PAD.left - PAD.right) / 24 - 6)"
        :y="H - PAD.bottom - (item.opens / maxValue) * (H - PAD.top - PAD.bottom)"
        :height="(item.opens / maxValue) * (H - PAD.top - PAD.bottom)"
        rx="3"
        fill="#3b82f6"
        opacity="0.85"
      >
        <title>{{ item.hour }}:00 - {{ item.hour + 1 }}:00 · {{ item.opens }}</title>
      </rect>
      <text
        v-if="item.hour % 3 === 0"
        :x="PAD.left + (i + 0.5) * ((W - PAD.left - PAD.right) / 24)"
        :y="H - 10" text-anchor="middle" font-size="10" fill="#64748b"
      >{{ item.hour }}h</text>
    </g>
  </svg>
</template>

<style scoped>
.chart-svg { width: 100%; height: auto; display: block; }
</style>
