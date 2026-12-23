import type { Component } from 'vue';
import {
  AppsOutline,
  BriefcaseOutline,
  BuildOutline,
  ChatbubblesOutline,
  DocumentTextOutline,
  FlaskOutline,
  FolderOpenOutline,
  GlobeOutline,
  GridOutline,
  LeafOutline,
  PeopleOutline,
  PieChartOutline,
  SchoolOutline,
  SearchOutline,
  ShieldCheckmarkOutline,
  SparklesOutline,
  SettingsOutline,
  BookOutline,
  CalendarOutline,
} from '@vicons/ionicons5';

export interface PortalIconOption {
  key: string;
  label: string;
  component: Component;
}

export const PORTAL_ICONS: PortalIconOption[] = [
  { key: 'grid', label: '网格', component: GridOutline },
  { key: 'apps', label: '应用', component: AppsOutline },
  { key: 'briefcase', label: '办公', component: BriefcaseOutline },
  { key: 'chatbubbles', label: '对话', component: ChatbubblesOutline },
  { key: 'flask', label: '工艺/实验', component: FlaskOutline },
  { key: 'document', label: '文档', component: DocumentTextOutline },
  { key: 'globe', label: '外网/门户', component: GlobeOutline },
  { key: 'folder', label: '资料库', component: FolderOpenOutline },
  { key: 'book', label: '知识', component: BookOutline },
  { key: 'people', label: '人力/组织', component: PeopleOutline },
  { key: 'piechart', label: '数据报表', component: PieChartOutline },
  { key: 'search', label: '检索', component: SearchOutline },
  { key: 'sparkles', label: 'AI 智能', component: SparklesOutline },
  { key: 'school', label: '学习培训', component: SchoolOutline },
  { key: 'build', label: '工程建造', component: BuildOutline },
  { key: 'calendar', label: '日程计划', component: CalendarOutline },
  { key: 'shield', label: '安全审计', component: ShieldCheckmarkOutline },
  { key: 'settings', label: '系统工具', component: SettingsOutline },
  { key: 'leaf', label: '党建/综合', component: LeafOutline },
];

export const ICON_MAP: Record<string, Component> = Object.fromEntries(
  PORTAL_ICONS.map((item) => [item.key, item.component]),
);

export const PRESET_COLORS = [
  '#1d4ed8',
  '#2563eb',
  '#0d9488',
  '#059669',
  '#7c3aed',
  '#ea580c',
  '#dc2626',
  '#475569',
];
