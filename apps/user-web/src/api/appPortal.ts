import { createApiClient } from './client'

export interface PortalVisibleApp {
  id: string
  categoryId: string
  name: string
  description: string
  icon: string
  iconUrl: string
  iconColor: string
  url: string
  openMode: 'iframe' | 'window'
  displayOrder: number
  tags: string[]
}

export interface PortalVisibleCategory {
  id: string
  name: string
  description?: string
  icon?: string
  color?: string
  displayOrder?: number
  apps: PortalVisibleApp[]
}

export interface PortalCatalog {
  categories: PortalVisibleCategory[]
  totalApps: number
}

const client = createApiClient({ baseURL: '/askai-api/api', timeout: 15000 })

export async function fetchVisiblePortalCatalog(): Promise<PortalCatalog> {
  const { data } = await client.get<PortalCatalog>('/app-portal/visible')
  return {
    categories: Array.isArray(data?.categories) ? data.categories : [],
    totalApps: typeof data?.totalApps === 'number' ? data.totalApps : 0,
  }
}
