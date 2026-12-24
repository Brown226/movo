import { createApiClient } from './client'
import { installAuthExpiryInterceptor } from './authExpiry'

const api = createApiClient({ baseURL: '/askai-api/api', timeout: 120000 })
installAuthExpiryInterceptor(api)

export type SessionExportFormat = 'md' | 'docx'

function filenameFromDisposition(header: unknown, fallback: string): string {
  const value = typeof header === 'string' ? header : ''
  const utf8 = /filename\*=UTF-8''([^;]+)/i.exec(value)
  if (utf8?.[1]) {
    try {
      return decodeURIComponent(utf8[1])
    } catch {
      // fall through to the plain filename parameter
    }
  }
  const plain = /filename="?([^";]+)"?/i.exec(value)
  return plain?.[1] || fallback
}

export async function exportSessionConversation(
  sessionId: string,
  format: SessionExportFormat,
): Promise<{ blob: Blob; filename: string }> {
  const response = await api.post(`/sessions/${sessionId}/export`, { format }, { responseType: 'blob' })
  const fallback = `conversation-${sessionId.slice(-8)}.${format}`
  return {
    blob: response.data as Blob,
    filename: filenameFromDisposition(response.headers?.['content-disposition'], fallback),
  }
}