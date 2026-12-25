function defaultAdminWebUrl(): string {
  const host = typeof window === 'undefined' ? '' : window.location.hostname
  if (host && host !== 'localhost' && host !== '127.0.0.1') {
    const protocol = typeof window === 'undefined' ? 'http:' : window.location.protocol
    return `${protocol}//${host}:3100`
  }
  return 'http://localhost:3100'
}

export function buildAdminSsoUrl(ssoToken: string): string {
  const configuredBase = String((import.meta as any).env?.VITE_ADMIN_WEB_URL || '').trim()
  const base = configuredBase || defaultAdminWebUrl()
  try {
    const url = new URL(base, window.location.origin)
    url.searchParams.set('sso_token', ssoToken)
    return url.toString()
  } catch {
    const separator = base.includes('?') ? '&' : '?'
    return `${base}${separator}sso_token=${encodeURIComponent(ssoToken)}`
  }
}
