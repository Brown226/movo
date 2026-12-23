import assert from 'node:assert/strict'
import test from 'node:test'
import { PortalUsageTracker, type PortalTelemetryEvent } from '../src/components/portal/portalTelemetry'

function setup() {
  const sent: PortalTelemetryEvent[][] = []
  let seq = 0
  const tracker = new PortalUsageTracker(events => sent.push(events), () => `session-${++seq}`)
  return { tracker, sent }
}

test('window opens do not start iframe session and never emit heartbeats', () => {
  const { tracker, sent } = setup()
  tracker.trackOpenWindow('app-1', true, 'card')
  assert.equal(tracker.activeSessionId, null)
  assert.equal(sent.length, 1)
  assert.equal(sent[0][0].openMode, 'window')

  tracker.sendHeartbeat(true)
  tracker.trackLoadTimeout()
  assert.equal(sent.length, 1)
})

test('iframe session emits heartbeat only when visible and closes once', () => {
  const { tracker, sent } = setup()
  tracker.trackOpenIframe('app-1', false)
  const sid = tracker.activeSessionId
  assert.ok(sid)

  tracker.sendHeartbeat(false)
  assert.equal(sent.length, 1)

  tracker.sendHeartbeat(true)
  tracker.sendHeartbeat(true)
  tracker.trackLoadTimeout()
  assert.equal(sent.length, 4)
  assert.ok(sent[1][0].sessionId === sid && sent[1][0].type === 'heartbeat')

  tracker.close('back')
  assert.equal(tracker.activeSessionId, null)
  assert.equal(sent.at(-1)?.[0].type, 'close')
  assert.equal(sent.at(-1)?.[0].reason, 'back')

  tracker.close('back')
  tracker.sendHeartbeat(true)
  assert.equal(sent.length, 5)
})

test('switching iframe apps closes previous session; jump-out records open plus health event', () => {
  const { tracker, sent } = setup()
  tracker.trackOpenIframe('app-1', false)
  tracker.trackOpenIframe('app-2', true)
  assert.equal(sent.length, 3)
  assert.equal(sent[1][0].type, 'close')
  assert.equal(sent[1][0].reason, 'switch')

  tracker.trackJumpOutWindow(true)
  const jumpBatch = sent.at(-1)!
  assert.equal(jumpBatch.length, 2)
  assert.equal(jumpBatch[0].type, 'open')
  assert.equal(jumpBatch[0].openChannel, 'jump_out')
  assert.equal(jumpBatch[0].openMode, 'window')
  assert.equal(jumpBatch[1].type, 'jump_out')
})
