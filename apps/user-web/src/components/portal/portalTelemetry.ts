export type PortalTelemetryEventType = 'open' | 'heartbeat' | 'close' | 'load_timeout' | 'jump_out'

export interface PortalTelemetryEvent {
  type: PortalTelemetryEventType
  sessionId: string
  appId: string
  openMode?: 'iframe' | 'window'
  openChannel?: 'card' | 'card_new_window' | 'jump_out'
  fromSearch?: boolean
  reason?: 'back' | 'switch' | 'unload'
}

type SendFn = (events: PortalTelemetryEvent[]) => void

function defaultSessionId(): string {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID()
  }
  return `ps-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`
}

export function sendPortalEvents(events: PortalTelemetryEvent[]): void {
  if (!events.length || typeof window === 'undefined') return
  try {
    const token = window.localStorage.getItem('auth_token') || ''
    void fetch('/askai-api/api/app-portal/events', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: JSON.stringify({ events }),
      keepalive: true,
    }).catch(() => {})
  } catch {
    // Telemetry must never interfere with opening or using an app.
  }
}

/**
 * Tracks app opens, visible-only heartbeats, session close and health events.
 * Timer scheduling lives in the page component; this class holds pure session state.
 */
export class PortalUsageTracker {
  private activeSession: { sessionId: string; appId: string } | null = null
  private readonly sendFn: SendFn
  private readonly idGen: () => string

  constructor(sendFn: SendFn = sendPortalEvents, idGen: () => string = defaultSessionId) {
    this.sendFn = sendFn
    this.idGen = idGen
  }

  get activeSessionId(): string | null {
    return this.activeSession?.sessionId || null
  }

  trackOpenWindow(appId: string, fromSearch: boolean, openChannel: 'card' | 'card_new_window' | 'jump_out' = 'card'): void {
    this.sendFn([{
      type: 'open', sessionId: this.idGen(), appId, openMode: 'window', openChannel, fromSearch,
    }])
  }

  trackOpenIframe(appId: string, fromSearch: boolean): void {
    if (this.activeSession) this.close('switch')
    const sessionId = this.idGen()
    this.activeSession = { sessionId, appId }
    this.sendFn([{
      type: 'open', sessionId, appId, openMode: 'iframe', openChannel: 'card', fromSearch,
    }])
  }

  sendHeartbeat(visible: boolean): void {
    if (!this.activeSession || !visible) return
    this.sendFn([{
      type: 'heartbeat', sessionId: this.activeSession.sessionId, appId: this.activeSession.appId,
    }])
  }

  trackLoadTimeout(): void {
    if (!this.activeSession) return
    this.sendFn([{
      type: 'load_timeout', sessionId: this.activeSession.sessionId, appId: this.activeSession.appId,
    }])
  }

  trackJumpOutWindow(fromSearch: boolean): void {
    if (!this.activeSession) return
    const sessionId = this.idGen()
    this.sendFn([
      {
        type: 'open', sessionId, appId: this.activeSession.appId, openMode: 'window',
        openChannel: 'jump_out', fromSearch,
      },
      {
        type: 'jump_out', sessionId, appId: this.activeSession.appId, openMode: 'window',
      },
    ])
  }

  close(reason: 'back' | 'switch' | 'unload'): void {
    if (!this.activeSession) return
    const { sessionId, appId } = this.activeSession
    this.activeSession = null
    this.sendFn([{ type: 'close', sessionId, appId, reason }])
  }
}
