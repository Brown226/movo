import { apiClient } from './client';

export interface AdminBranding {
  brandName: string;
  rootDepartmentName: string;
}

export async function getAdminBranding(): Promise<Partial<AdminBranding>> {
  const { data } = await apiClient.get('/api/branding');
  return (data && typeof data === 'object' ? data : {}) as Partial<AdminBranding>;
}