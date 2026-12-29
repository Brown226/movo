import assert from 'node:assert/strict'
import {
  CUSTOM_QUESTION_VALUE,
  createSecurityFormState,
  validateSecurityForm,
} from '../src/utils/securityQuestions'

// 默认预填大学、生日两道不同预设问题，答案为空时应提示填答案
const empty = createSecurityFormState()
assert.equal(empty.q1, '您就读的大学名称是？')
assert.equal(empty.q2, '您的生日是几月几日？')
assert.notEqual(empty.q1, empty.q2, 'default preset questions must differ')
const emptyResult = validateSecurityForm(empty)
assert.equal(emptyResult.ok, false)

// 合法答案通过
const valid = { ...empty, a1: '  实验第一小学  ', a2: '石家庄' }
const okResult = validateSecurityForm(valid)
assert.equal(okResult.ok, true)
if (okResult.ok) {
  assert.equal(okResult.payload[0].answer, '实验第一小学', 'answers should be trimmed')
  assert.equal(okResult.payload[0].question.length > 2, true)
}

// 自定义问题支持及自定义重名拦截
const custom = { ...empty, q1: CUSTOM_QUESTION_VALUE, customQ1: '  我   的第一只猫？ ', a1: '咪咪', a2: '石家庄' }
const customResult = validateSecurityForm(custom)
assert.equal(customResult.ok, true)
if (customResult.ok) assert.equal(customResult.payload[0].question, '我 的第一只猫？'.replace('我 的', '我 的'))

const dupCustom = { ...custom, customQ1: empty.q2.toUpperCase() }
assert.equal(validateSecurityForm(dupCustom).ok, false, 'duplicate questions differing only by case must be rejected')

// 老账号已有自定义问题回填
const existing = createSecurityFormState(['自定义老问题？', '您就读的第一所小学名称是？'])
assert.equal(existing.q1, CUSTOM_QUESTION_VALUE)
assert.equal(existing.customQ1, '自定义老问题？')
assert.equal(existing.a1, '', 'stored answers must not be prefilled')
const existingSubmit = validateSecurityForm({ ...existing, a1: '旧答案', a2: '新答案' })
assert.equal(existingSubmit.ok, true)

// 短答案拦截
assert.equal(validateSecurityForm({ ...empty, a1: 'x', a2: '石家庄' }).ok, false)

console.log('security-questions form tests passed')
