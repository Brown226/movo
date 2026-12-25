import { createApiClient } from './client'

const api = createApiClient({ baseURL: '/askai-api/api', timeout: 10000 })

export type NoticeKind = 'info' | 'warning' | 'maintenance' | 'release'

export interface GlobalNotice {
  id: string
  title: string
  body: string
  kind: NoticeKind
  audience: 'all' | 'users' | 'admins'
  version?: string
  pinned?: boolean
  startsAt?: string | null
  endsAt?: string | null
  createdAt?: string | null
}

export interface ActiveNoticesPayload {
  items: GlobalNotice[]
  serverVersion?: string
}

export async function getActiveNotices(): Promise<ActiveNoticesPayload> {
  const response = await api.get('/notifications', { params: { audience: 'users' } })
  return response.data?.data ?? response.data
}

export async function getNoticeHistory(): Promise<GlobalNotice[]> {
  const response = await api.get('/notifications', { params: { audience: 'users', history: true } })
  return (response.data?.data ?? response.data)?.items ?? []
}

export interface NoticeReceipts {
  seenIds: string[]
  ackIds: string[]
}

export async function getNoticeReceipts(): Promise<NoticeReceipts> {
  const response = await api.get('/notifications/receipts')
  return response.data?.data ?? response.data
}

export async function markNoticeSeen(id: string): Promise<void> {
  await api.post(`/notifications/${encodeURIComponent(id)}/seen`)
}

export async function markNoticeAck(id: string): Promise<void> {
  await api.post(`/notifications/${encodeURIComponent(id)}/ack`)
}
