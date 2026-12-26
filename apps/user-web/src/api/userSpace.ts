import { createApiClient } from './client'
import type { PersonalKnowledge } from './personalKnowledge'

const api = createApiClient({ baseURL: '/askai-api/api', timeout: 120000 })
const dataOf = <T>(res: { data?: any }): T => res.data?.data ?? res.data

export type UserSpaceCategoryKey = 'artifacts' | 'uploads' | 'knowledge' | 'execution'

export interface UserSpaceCategory {
  key: UserSpaceCategoryKey
  bytes: number
  count: number
  targetRatio: number
  targetBytes: number
  percentOfUsed: number
  percentOfLimit: number
  overTarget: boolean
}

export interface UserSpaceOverview {
  limitBytes: number
  usedBytes: number
  remainingBytes: number
  percentUsed: number
  overQuota: boolean
  categories: UserSpaceCategory[]
  updatedAt: string
}

export interface UserSpaceUploadItem {
  id: string
  objectPath: string
  name: string
  size: number
  contentType: string
  kind: 'image' | 'document'
  conversationId: string
  conversationTitle: string
  createdAt: string
  url?: string
}

export interface UserSpaceExecutionItem {
  path: string
  name: string
  size: number
  modifiedAt: string
  kind: 'input' | 'output' | 'workspace'
  conversationId: string
  conversationTitle: string
}

export interface UserSpaceExecutionResult {
  items: UserSpaceExecutionItem[]
  totalBytes: number
  totalFiles: number
  truncated: boolean
}

export async function fetchUserSpaceOverview() {
  return dataOf<UserSpaceOverview>(await api.get('/user-space/overview'))
}

export async function fetchUserSpaceUploads() {
  return dataOf<{ items: UserSpaceUploadItem[]; totalBytes: number }>(await api.get('/user-space/uploads'))
}

export async function deleteUserSpaceUploads(objectPaths: string[]) {
  return dataOf<{ deleted: number; freedBytes: number }>(await api.post('/user-space/uploads/delete', { objectPaths }))
}

export async function fetchUserSpaceKnowledge(page = 1, pageSize = 50, keyword = '') {
  return dataOf<{ items: PersonalKnowledge[]; total: number; page: number; pageSize: number }>(
    await api.get('/user-space/knowledge', { params: { page, pageSize, keyword } }),
  )
}

export async function fetchUserSpaceExecution() {
  return dataOf<UserSpaceExecutionResult>(await api.get('/user-space/execution'))
}

export async function deleteUserSpaceExecutionPaths(paths: string[]) {
  return dataOf<{ deleted: number; freedBytes: number }>(await api.post('/user-space/execution/delete', { paths }))
}

export async function clearUserSpaceExecution(scope: 'all' | 'workspace' | 'conversation', conversationId = '') {
  return dataOf<{ deleted: number; freedBytes: number }>(
    await api.post('/user-space/execution/clear', { scope, conversationId }),
  )
}
