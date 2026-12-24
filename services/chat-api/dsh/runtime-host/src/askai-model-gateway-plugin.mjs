import { LlmAdapter, LlmError } from '@deepseek-ai/dsh-llm'

import { stableModelRequest } from './official-host/model-request-compat.mjs'
import { compatibleModelToolCall } from './official-host/model-tool-call-compat.mjs'
import { GatewayImages } from './gateway-images.mjs'

async function *readNdjson(response) {
  if (response.body === null) throw new Error('MOVO Model Gateway returned an empty stream')
  const decoder = new TextDecoder()
  let buffer = ''
  for await (const chunk of response.body) {
    buffer += decoder.decode(chunk, { stream: true })
    while (buffer.includes('\n')) {
      const index = buffer.indexOf('\n')
      const line = buffer.slice(0, index).trim()
      buffer = buffer.slice(index + 1)
      if (line) yield JSON.parse(line)
    }
  }
  buffer += decoder.decode()
  if (buffer.trim()) yield JSON.parse(buffer)
}

export class AskaiModelGatewayAdapter extends LlmAdapter {
  #images = new GatewayImages()
  #knowledgeModeBySession = new Map()

  constructor(config, attachments) {
    super()
    this.config = Object.freeze(structuredClone(config))
    this.attachments = attachments
  }

  updateCredential({ gatewayUrl, accessToken }) {
    if (!gatewayUrl || !accessToken) throw new Error('MOVO Model Gateway credential is incomplete')
    this.config = Object.freeze({ ...this.config, gatewayUrl, accessToken })
  }

  setKnowledgeMode(sessionId, enabled) {
    this.#knowledgeModeBySession.set(sessionId, enabled === true)
  }

  clearKnowledgeMode(sessionId) {
    this.#images.clear(sessionId)
    this.#knowledgeModeBySession.delete(sessionId)
  }

  async listModels(provider) {
    return [{
      id: this.config.modelName,
      name: this.config.displayName || this.config.modelName,
      provider,
      contextWindow: this.config.contextWindow || undefined,
      inputModalities: this.config.visionEnabled ? ['text', 'image'] : ['text'],
    }]
  }

  async resolveModel(provider, model) {
    if (model !== this.config.modelName) throw new Error(`profile model mismatch: ${model}`)
    return {
      provider,
      id: model,
      name: this.config.displayName || model,
      context: this.config.contextWindow ? { contextWindow: this.config.contextWindow } : undefined,
      defaultMaxTokens: this.config.maxOutputTokens || undefined,
      inputModalities: this.config.visionEnabled ? ['text', 'image'] : ['text'],
    }
  }

  async *stream(options) {
    const request = stableModelRequest(options)
    const response = await this.#images.send(this.config, this.attachments, {
      profileVersion: this.config.profileVersion,
      modelInstanceId: this.config.modelInstanceId,
      provider: options.provider,
      model: options.model,
      system: request.system,
      messages: request.messages,
      tools: options.tools,
      maxTokens: options.maxTokens,
      sessionId: options.sessionId,
      knowledgeQaEnabled: this.#knowledgeModeBySession.get(options.sessionId) === true,
    }, options.signal)
    if (!response.ok) {
      const payload = await response.json().catch(() => ({}))
      const code = payload?.error?.code ?? 'askai_model_gateway_error'
      const message = payload?.error?.message ?? `MOVO Model Gateway returned ${response.status}`
      throw new LlmError(message, String(code).toUpperCase(), { status: response.status })
    }
    let totalText = ''
    let totalReasoning = ''
    let current = null // null | { kind: 'text'|'reasoning', index: number, text: string }
    let nextBlockIndex = 0
    let hasToolCall = false
    let usage
    let finishReason = { kind: 'stop' }

    const closeCurrent = function* () {
      if (!current) return
      const block = current.kind === 'reasoning'
        ? { type: 'reasoning', text: current.text }
        : { type: 'text', text: current.text }
      yield { type: 'block-end', index: current.index, block }
      current = null
      nextBlockIndex += 1
    }

    for await (const event of readNdjson(response)) {
      if (event?.type === 'reasoning-delta') {
        const delta = String(event.text ?? '')
        if (!delta) continue
        totalReasoning += delta
        if (!current || current.kind !== 'reasoning') {
          for (const chunk of closeCurrent()) yield chunk
          current = { kind: 'reasoning', index: nextBlockIndex, text: '' }
          yield { type: 'block-start', index: current.index, blockType: 'reasoning' }
        }
        current.text += delta
        yield { type: 'reasoning-delta', index: current.index, text: delta }
      } else if (event?.type === 'text-delta') {
        const delta = String(event.text ?? '')
        if (!delta) continue
        totalText += delta
        if (!current || current.kind !== 'text') {
          for (const chunk of closeCurrent()) yield chunk
          current = { kind: 'text', index: nextBlockIndex, text: '' }
          yield { type: 'block-start', index: current.index, blockType: 'text' }
        }
        current.text += delta
        yield { type: 'text-delta', index: current.index, text: delta }
      } else if (event?.type === 'tool-call') {
        const compatible = compatibleModelToolCall(event)
        for (const chunk of closeCurrent()) yield chunk
        hasToolCall = true
        const id = String(compatible.id ?? '')
        const name = String(compatible.name ?? '')
        const args = String(compatible.arguments ?? '{}')
        yield { type: 'block-start', index: nextBlockIndex, blockType: 'tool-call' }
        yield { type: 'tool-call-delta', index: nextBlockIndex, id, name, argumentsDelta: args }
        yield { type: 'block-end', index: nextBlockIndex, block: { type: 'tool-call', id, name, arguments: args } }
        nextBlockIndex += 1
      } else if (event?.type === 'usage') {
        usage = event.usage
      } else if (event?.type === 'finish') {
        finishReason = event.reason ?? finishReason
      } else if (event?.type === 'error') {
        const code = event.error?.code ?? 'askai_model_gateway_error'
        const message = event.error?.message ?? 'MOVO Model Gateway stream failed'
        throw new LlmError(message, String(code).toUpperCase(), { retryable: Boolean(event.error?.retryable) })
      }
    }
    if (!totalText && !totalReasoning && nextBlockIndex === 0 && !hasToolCall) {
      throw new LlmError('MOVO Model Gateway returned no text or tool calls', 'EMPTY_MODEL_RESPONSE', { retryable: true })
    }
    for (const chunk of closeCurrent()) yield chunk
    if (usage !== undefined) yield { type: 'usage', usage }
    yield { type: 'finish', reason: finishReason }
  }
}

export const name = 'askai-model-gateway'
export const inject = ['llm']

export function apply(ctx, config) {
  if (!config?.gatewayUrl || !config?.accessToken || !config?.modelInstanceId || !config?.modelName) {
    throw new Error('MOVO Model Gateway profile is incomplete')
  }
  return ctx.llm.registerAdapter(['askai-model-gateway'], new AskaiModelGatewayAdapter(config))
}
