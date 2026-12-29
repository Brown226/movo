import { createApiClient } from './client'

const api = createApiClient({ baseURL: '/askai-api/api', timeout: 15000 })

export interface ProductCapabilitiesPayload {
  edition: string
  extensionId: string
  features: Record<string, boolean>
  brandName?: string
  rootDepartmentName?: string
  registrationMode?: 'self' | 'invite'
  emailRecoveryEnabled?: boolean
}

export async function getProductCapabilities(): Promise<ProductCapabilitiesPayload> {
  const response = await api.get('/product/capabilities')
  return response.data?.data ?? response.data
}