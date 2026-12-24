<script setup lang="ts">
import { onMounted, watch } from 'vue'
import type { PromptGuideCategory, PromptGuideConfigTarget, PromptGuideItem } from './promptGuideConfig'
import { promptGuideUiIcons } from './promptGuideConfig'
import { t, translateSourceText, useLocale } from '../../composables/i18n'
import { localizePromptGuidePrompt } from './promptGuidePrompts'

const props = defineProps<{
  activeKey: string | null
  categories: PromptGuideCategory[]
  activeCategory: PromptGuideCategory | null
  notice: { title: string; description: string; target: PromptGuideConfigTarget } | null
  selectCategory: (key: string) => void
  cancelClose: () => void
  scheduleClose: () => void
  useItem: (item: PromptGuideItem) => unknown
  openConfig: (target: PromptGuideConfigTarget) => void
}>()

function ensureCategory() {
  if (!props.activeKey && props.categories.length) {
    props.selectCategory(props.categories[0].key)
  }
}

const { locale } = useLocale()

onMounted(ensureCategory)
watch(() => props.categories.map(item => item.key).join('|'), ensureCategory)

function promptPreview(item: PromptGuideItem): string {
  const localized = localizePromptGuidePrompt(translateSourceText(item.prompt || ''), locale.value)
  const text = localized.replace(/\s+/g, ' ').trim()
  return text.length > 32 ? `${text.slice(0, 32)}…` : text
}
</script>

<template>
  <div class="prompt-guide" role="region" :aria-label="t('legacy.task_guide')">
    <div class="prompt-guide-tabs" role="tablist" :aria-label="t('legacy.task_guide')">
      <button
        v-for="category in categories"
        :key="category.key"
        type="button"
        class="prompt-guide-tab"
        :class="[{ 'is-active': activeKey === category.key }]"
        role="tab"
        :aria-selected="activeKey === category.key"
        @click="selectCategory(category.key)"
      >
        <span class="prompt-guide-tab-icon"><span v-html="category.icon"></span></span>
        <span>{{ translateSourceText(category.label) }}</span>
      </button>
    </div>

    <transition name="prompt-guide-fade" mode="out-in">
      <div v-if="activeCategory" :key="activeCategory.key" class="prompt-guide-cards-wrap">
        <div class="prompt-guide-cards">
          <button
            v-for="item in activeCategory.items"
            :key="item.label"
            type="button"
            class="prompt-guide-card"
            :class="{ 'is-locked': !item.available }"
            @click="useItem(item)"
          >
            <span class="prompt-guide-card-top">
              <span class="prompt-guide-card-icon"><span v-html="item.icon"></span></span>
              <span class="prompt-guide-card-title">{{ translateSourceText(item.label) }}</span>
              <span v-if="!item.available" class="prompt-guide-lock">
                <span v-html="promptGuideUiIcons.lock"></span>
                {{ t('legacy.setup_required') }}
              </span>
            </span>
            <span v-if="item.prompt" class="prompt-guide-card-desc">{{ promptPreview(item) }}</span>
          </button>
        </div>

        <div v-if="notice" class="prompt-guide-notice" role="status">
          <div class="min-w-0 flex-1">
            <div class="prompt-guide-notice-title">{{ translateSourceText(notice.title) }}</div>
            <div class="prompt-guide-notice-desc">{{ translateSourceText(notice.description) }}</div>
          </div>
          <button type="button" class="prompt-guide-config-btn" @click="openConfig(notice.target)">
            {{ t('legacy.configure') }}
          </button>
        </div>
      </div>
    </transition>
  </div>
</template>

<style scoped src="./promptGuide.css"></style>
