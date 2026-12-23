import { apiClient } from './client';

export type AnalyticsOpenModeFilter = 'all' | 'iframe' | 'window';
export type AnalyticsSortBy = 'opens' | 'users' | 'avgDuration' | 'share';
export type AnalyticsSortOrder = 'asc' | 'desc';

export interface AnalyticsBaseParams {
  start: string;
  end: string;
  categoryId?: string;
  openMode?: AnalyticsOpenModeFilter;
}

export interface AnalyticsAppsParams extends AnalyticsBaseParams {
  keyword?: string;
  sortBy?: AnalyticsSortBy;
  sortOrder?: AnalyticsSortOrder;
  page?: number;
  pageSize?: number;
}

export interface AnalyticsSummary {
  opens: number;
  prevOpens: number;
  openChangePct: number | null;
  users: number;
  prevUsers: number;
  userChangePct: number | null;
  avgOpensPerUser: number;
  avgDurationSeconds: number;
  iframeOpens: number;
  loadTimeoutCount: number;
  loadSuccessRate: number;
}

export interface TrendPoint {
  bucket: string;
  label: string;
  opens: number;
  users: number;
}

export interface DeptStat {
  deptId?: string;
  deptName: string;
  opens: number;
  users: number;
}

export interface TopUserRow {
  userId?: string;
  userName: string;
  username?: string;
  deptName: string;
  opens: number;
  durationSeconds: number;
}

export interface RecentUsageRow {
  id: string;
  userName: string;
  username: string;
  deptName: string;
  appId: string;
  appName: string;
  openMode: string;
  startedAt: string;
  activeSeconds: number;
  closed: boolean;
}

export interface ZeroClickApp {
  appId: string;
  name: string;
  categoryName: string;
  openMode: string;
  url: string;
}

export interface LoadErrorItem {
  appId: string;
  appName: string;
  userName: string;
  deptName: string;
  occurredAt: string;
}

export interface JumpOutRow {
  appId: string;
  appName: string;
  jumpOutCount: number;
  jumpOutRate: number | null;
}

export interface AnalyticsOverview {
  summary: AnalyticsSummary;
  trend: TrendPoint[];
  hourly: { hour: number; opens: number }[];
  departments: DeptStat[];
  topUsers: TopUserRow[];
  recent: RecentUsageRow[];
  health: {
    zeroClickApps: ZeroClickApp[];
    loadErrors: LoadErrorItem[];
    jumpOutTop: JumpOutRow[];
  };
  meta: { start: string; end: string; prevStart: string; prevEnd: string };
}

export interface AnalyticsAppRow {
  appId: string;
  name: string;
  categoryId: string;
  categoryName: string;
  status: 'active' | 'disabled' | 'deleted' | string;
  openMode: string;
  opens: number;
  users: number;
  avgOpensPerUser: number;
  avgDurationSeconds: number;
  prevOpens: number;
  changePct: number | null;
  sharePct: number;
  lastUsedAt: string;
}

export interface AnalyticsAppsPage {
  items: AnalyticsAppRow[];
  total: number;
  page: number;
  pageSize: number;
  filteredTotalOpens: number;
}

export interface AnalyticsAppDetail {
  app: AnalyticsAppRow;
  trend: TrendPoint[];
  departments: DeptStat[];
  topUsers: Omit<TopUserRow, 'userId' | 'username'>[];
  recent: RecentUsageRow[];
}

function withCommon(params: AnalyticsBaseParams) {
  return {
    ...params,
    categoryId: params.categoryId || '',
    openMode: params.openMode || 'all',
    tzOffset: new Date().getTimezoneOffset(),
  };
}

export async function fetchAnalyticsOverview(params: AnalyticsBaseParams): Promise<AnalyticsOverview> {
  return (await apiClient.get('/api/app-portal/analytics/overview', { params: withCommon(params) })).data;
}

export async function fetchAnalyticsApps(params: AnalyticsAppsParams): Promise<AnalyticsAppsPage> {
  return (await apiClient.get('/api/app-portal/analytics/apps', { params: withCommon(params) })).data;
}

export async function fetchAnalyticsAppDetail(appId: string, params: AnalyticsBaseParams): Promise<AnalyticsAppDetail> {
  return (await apiClient.get(`/api/app-portal/analytics/apps/${encodeURIComponent(appId)}`, {
    params: withCommon(params),
  })).data;
}

export async function exportAnalyticsApps(params: AnalyticsAppsParams): Promise<Blob> {
  return (await apiClient.get('/api/app-portal/analytics/export', {
    params: withCommon(params),
    responseType: 'blob',
    timeout: 120000,
  })).data;
}
