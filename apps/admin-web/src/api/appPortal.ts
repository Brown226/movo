import { apiClient } from './client';

export type PortalOpenMode = 'iframe' | 'window';
export type PortalStatus = 'active' | 'disabled';

export interface VisibilityScope {
  scopeType: 'all' | 'scoped';
  departmentIds: string[];
  roleIds: string[];
}

export interface PortalCategory {
  id: string;
  name: string;
  code: string;
  description: string;
  icon: string;
  color: string;
  displayOrder: number;
  status: PortalStatus;
  visibility: VisibilityScope;
  appCount: number;
  createdAt: string;
  updatedAt: string;
}

export interface PortalApp {
  id: string;
  categoryId: string;
  name: string;
  description: string;
  icon: string;
  iconUrl?: string;
  iconColor: string;
  url: string;
  openMode: PortalOpenMode;
  displayOrder: number;
  status: PortalStatus;
  visibility: VisibilityScope;
  tags: string[];
  createdAt: string;
  updatedAt: string;
}

export interface PortalSummary {
  categoryCount: number;
  activeCategoryCount: number;
  appCount: number;
  activeAppCount: number;
  iframeCount: number;
  windowCount: number;
  scopedCount: number;
}

export type CategoryDraft = Omit<PortalCategory, 'id' | 'code' | 'appCount' | 'createdAt' | 'updatedAt'>;
export type AppDraft = Omit<PortalApp, 'id' | 'createdAt' | 'updatedAt'>;

export async function fetchPortalCategories(): Promise<PortalCategory[]> {
  return (await apiClient.get('/api/app-portal/categories')).data.items;
}

export async function createPortalCategory(payload: CategoryDraft): Promise<PortalCategory> {
  return (await apiClient.post('/api/app-portal/categories', payload)).data;
}

export async function updatePortalCategory(id: string, payload: CategoryDraft): Promise<PortalCategory> {
  return (await apiClient.put(`/api/app-portal/categories/${id}`, payload)).data;
}

export async function deletePortalCategory(id: string): Promise<void> {
  await apiClient.delete(`/api/app-portal/categories/${id}`);
}

export async function fetchPortalApps(params?: { categoryId?: string; statusFilter?: string; keyword?: string }): Promise<PortalApp[]> {
  return (await apiClient.get('/api/app-portal/apps', { params })).data.items;
}

export async function createPortalApp(payload: AppDraft): Promise<PortalApp> {
  return (await apiClient.post('/api/app-portal/apps', payload)).data;
}

export async function updatePortalApp(id: string, payload: AppDraft): Promise<PortalApp> {
  return (await apiClient.put(`/api/app-portal/apps/${id}`, payload)).data;
}

export async function deletePortalApp(id: string): Promise<void> {
  await apiClient.delete(`/api/app-portal/apps/${id}`);
}

export async function fetchPortalSummary(): Promise<PortalSummary> {
  return (await apiClient.get('/api/app-portal/summary')).data;
}
