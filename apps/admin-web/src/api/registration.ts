import { apiClient } from './client';

export type RegistrationMode = 'self' | 'invite';

export async function getRegistrationMode(): Promise<RegistrationMode> {
  const { data } = await apiClient.get('/api/registration-mode');
  return data?.data?.mode === 'invite' ? 'invite' : 'self';
}

export async function updateRegistrationMode(mode: RegistrationMode): Promise<RegistrationMode> {
  const { data } = await apiClient.put('/api/registration-mode', { mode });
  return data?.data?.mode === 'invite' ? 'invite' : 'self';
}
