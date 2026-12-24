import assert from 'node:assert/strict'
import { createExecutionStoreV3 } from '../src/features/execution-v3/stores/executionStore'
import { failureMessageKey } from '../src/features/execution-v3/domain/failureMessage'

function ev(id: string, type: any, itemId: string | null, itemKind: any, text: string, rev: number, code?: string) {
  return {
    v: 3, event_id: id, id, ts: rev * 1000, type, item_id: itemId, item_kind: itemKind,
    revision: rev, stream_seq: rev, payload: { ...(text ? { text } : {}), ...(code ? { code } : {}) },
  }
}

const store = createExecutionStoreV3()
store.applyEvent(ev('r1', 'run.started', null, null, '', 1))
store.applyEvent(ev('d1', 'item.delta', 'r:1', 'reasoning', '先分析', 2))
store.applyEvent(ev('d2', 'item.delta', 'r:1', 'reasoning', '问题', 3))
assert.equal((store.state.items['r:1'] as any).payload.text, '先分析问题')
assert.equal((store.state.items['r:1'] as any).status, 'running')

store.applyEvent(ev('c1', 'item.completed', 'r:1', 'reasoning', '先分析问题', 4))
assert.equal((store.state.items['r:1'] as any).payload.text, '先分析问题', 'completed must overwrite, not append')
assert.equal((store.state.items['r:1'] as any).status, 'completed')

// History reload dedupes event_ids
const replay = createExecutionStoreV3([
  ev('r1', 'run.started', null, null, '', 1),
  ev('d1', 'item.delta', 'r:1', 'reasoning', '先', 2),
  ev('d1', 'item.delta', 'r:1', 'reasoning', '先', 2),
  ev('d2', 'item.delta', 'r:1', 'reasoning', '想', 3),
])
assert.equal((replay.state.items['r:1'] as any).payload.text, '先想')

const s2 = createExecutionStoreV3()
s2.applyEvent(ev('r1', 'run.started', null, null, '', 1))
s2.applyEvent(ev('d1', 'item.delta', 'r:2', 'reasoning', '思考中', 2))
s2.applyEvent(ev('rc', 'run.completed', null, null, '', 5))
assert.equal((s2.state.items['r:2'] as any).status, 'completed')

assert.equal(failureMessageKey('MODEL_CALLBACK_UNREACHABLE'), 'pa.runtime.model_callback_unreachable')
assert.equal(failureMessageKey('MODEL_PROVIDER_UNREACHABLE'), 'pa.runtime.model_provider_unreachable')
console.log('pa-reasoning-failure tests passed')
