<script setup lang="ts">
import { computed } from 'vue';
import { t } from '@/composables/i18n';
import type { TrendPoint } from '@/api/appPortalAnalytics';

const props = defineProps<{ points: TrendPoint[] }>();

const W = 720;
const H = 220;
const PAD = { left: 38, right: 16, top: 22, bottom: 32 };

const maxValue = computed(() => {
  const peak = props.points.reduce((m, p) => Math.max(m, p.opens, p.users), 0);
  if (peak <= 5) return 5;
  return Math.ceil(peak * 1.2);
});

const yTicks = computed(() => {
  const steps = 4;
  return Array.from({ length: steps + 1 }, (_, i) => ({
    value: Math.round((maxValue.value / steps) * i),
    y: H - PAD.bottom - ((H - PAD.top - PAD.bottom) * i) / steps,
  }));
});

function xAt(index: number): number {
  const innerW = W - PAD.left - PAD.right;
  if (props.points.length <= 1) return PAD.left + innerW / 2;
  return PAD.left + (innerW * index) / (props.points.length - 1);
}

function yAt(value: number): number {
  return H - PAD.bottom - (value / maxValue.value) * (H - PAD.top - PAD.bottom);
}

const opensPoly = computed(() =>
  props.points.map((p, i) => `${xAt(i).toFixed(1)},${yAt(p.opens).toFixed(1)}`).join(' '),
);
const usersPoly = computed(() =>
  props.points.map((p, i) => `${xAt(i).toFixed(1)},${yAt(p.users).toFixed(1)}`).join(' '),
);

const labelEvery = computed(() => Math.max(1, Math.ceil(props.points.length / 8)));
</script>

<template>
  <div class="trend-chart">
    <div class="chart-legend">
      <span class="legend-item"><i class="dot dot-opens" />{{ t('portalAnalytics.opensSeries') }}</span>
      <span class="legend-item"><i class="dot dot-users" />{{ t('portalAnalytics.usersSeries') }}</span>
    </div>
    <svg :viewBox="`0 0 ${W} ${H}`" class="chart-svg" role="img" :aria-label="t('portalAnalytics.trendTitle')">
      <g v-for="tick in yTicks" :key="tick.y">
        <line :x1="PAD.left" :x2="W - PAD.right" :y1="tick.y" :y2="tick.y" stroke="#e2e8f0" stroke-dasharray="3 3" />
        <text :x="PAD.left - 8" :y="tick.y + 4" text-anchor="end" font-size="11" fill="#64748b">{{ tick.value }}</text>
      </g>
      <polyline fill="none" stroke="#2563eb" stroke-width="2.2" :points="opensPoly" />
      <polyline fill="none" stroke="#10b981" stroke-width="2.2" :points="usersPoly" />
      <g v-for="(p, i) in points" :key="p.bucket">
        <circle v-if="i % labelEvery === 0 || i === points.length - 1" :cx="xAt(i)" :cy="yAt(p.opens)" r="3" fill="#2563eb" />
        <text
          v-if="i % labelEvery === 0 || i === points.length - 1"
          :x="xAt(i)" :y="H - 10" text-anchor="middle" font-size="11" fill="#64748b"
        >{{ p.label }}</text>
        <rect
          :x="xAt(i) - 10" :y="PAD.top - 10" width="20" :height="H - PAD.top - PAD.bottom + 10"
          fill="transparent"
        >
          <title>{{ p.label }} · {{ t('portalAnalytics.opensSeries') }}: {{ p.opens }} · {{ t('portalAnalytics.usersSeries') }}: {{ p.users }}</title>
        </rect>
      </g>
    </svg>
  </div>
</template>

<style scoped>
.chart-svg { width: 100%; height: auto; display: block; }
.chart-legend { display: flex; justify-content: flex-end; gap: 16px; font-size: 12px; color: #64748b; margin-bottom: 4px; }
.legend-item { display: inline-flex; align-items: center; gap: 6px; }
.dot { width: 9px; height: 9px; border-radius: 999px; display: inline-block; }
.dot-opens { background: #2563eb; }
.dot-users { background: #10b981; }
</style>
