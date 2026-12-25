import { apiClient } from './client';

export type NoticeKind = 'info' | 'warning' | 'maintenance' | 'release';
export type NoticeAudience = 'all' | 'users' | 'admins';

export interface NoticeStats {
  totalUsers: number;
  seenCount: number;
  ackCount: number;
  unseenCount: number;
}

export interface NoticeRecipient {
  userId: string;
  username: string;
  name: string;
  seenAt?: string | null;
  acknowledgedAt?: string | null;
}

export interface NoticeRecipients {
  stats: NoticeStats;
  acknowledged: NoticeRecipient[];
  seen: NoticeRecipient[];
  unseen: NoticeRecipient[];
}

export interface GlobalNotice {
  id: string;
  title: string;
  body: string;
  kind: NoticeKind;
  audience: NoticeAudience;
  version: string;
  enabled: boolean;
  pinned: boolean;
  startsAt?: string | null;
  endsAt?: string | null;
  createdBy?: string;
  createdAt?: string;
  updatedAt?: string;
  stats?: NoticeStats | null;
}

export type NoticePayload = Omit<GlobalNotice, 'id' | 'createdBy' | 'createdAt' | 'updatedAt' | 'stats'>;

export async function listNotices(): Promise<GlobalNotice[]> {
  const { data } = await apiClient.get('/api/notifications');
  return data?.items ?? [];
}

export async function getActiveNotices(audience: NoticeAudience = 'admins'): Promise<GlobalNotice[]> {
  const { data } = await apiClient.get('/api/public/notifications', { params: { audience } });
  return data?.items ?? [];
}

export async function createNotice(payload: NoticePayload): Promise<GlobalNotice> {
  const { data } = await apiClient.post('/api/notifications', payload);
  return data.item;
}

export async function updateNotice(id: string, payload: NoticePayload): Promise<GlobalNotice> {
  const { data } = await apiClient.put(`/api/notifications/${id}`, payload);
  return data.item;
}

export async function deleteNotice(id: string): Promise<void> {
  await apiClient.delete(`/api/notifications/${id}`);
}

export async function getNoticeReceipts(): Promise<{ seenIds: string[]; ackIds: string[] }> {
  const { data } = await apiClient.get('/api/notifications/receipts');
  return data;
}

export async function markNoticeSeen(id: string): Promise<void> {
  await apiClient.post(`/api/notifications/${id}/seen`);
}

export async function markNoticeAck(id: string): Promise<void> {
  await apiClient.post(`/api/notifications/${id}/ack`);
}

export async function getNoticeRecipients(id: string): Promise<NoticeRecipients> {
  const { data } = await apiClient.get(`/api/notifications/${id}/recipients`);
  return data;
}
