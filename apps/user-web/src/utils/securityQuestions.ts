export interface SecurityFormState {
  q1: string
  customQ1: string
  a1: string
  q2: string
  customQ2: string
  a2: string
}

export interface SecurityQuestionPair {
  question: string
  answer: string
}

export const CUSTOM_QUESTION_VALUE = '__custom__'

export const PRESET_SECURITY_QUESTIONS = [
  '您就读的大学名称是？',
  '您的生日是几月几日？',
  '您的出生地（城市或县）是？',
  '您就读的第一所小学名称是？',
  '您的第一份工作单位名称是？',
  '您最喜欢的食物是？',
  '您的第一只宠物叫什么名字？',
  '您最尊敬的人是谁？',
]

export function createSecurityFormState(existingQuestions?: string[]): SecurityFormState {
  const first = existingQuestions?.[0] || ''
  const second = existingQuestions?.[1] || ''
  return {
    q1: first ? (PRESET_SECURITY_QUESTIONS.includes(first) ? first : CUSTOM_QUESTION_VALUE) : PRESET_SECURITY_QUESTIONS[0],
    customQ1: first && !PRESET_SECURITY_QUESTIONS.includes(first) ? first : '',
    a1: '',
    q2: second
      ? (PRESET_SECURITY_QUESTIONS.includes(second) ? second : CUSTOM_QUESTION_VALUE)
      : PRESET_SECURITY_QUESTIONS[1],
    customQ2: second && !PRESET_SECURITY_QUESTIONS.includes(second) ? second : '',
    a2: '',
  }
}

export function validateSecurityForm(
  state: SecurityFormState,
): { ok: true; payload: SecurityQuestionPair[] } | { ok: false; message: string } {
  const question1 = (state.q1 === CUSTOM_QUESTION_VALUE ? state.customQ1 : state.q1).trim().replace(/\s+/g, ' ')
  const question2 = (state.q2 === CUSTOM_QUESTION_VALUE ? state.customQ2 : state.q2).trim().replace(/\s+/g, ' ')
  const answer1 = state.a1.trim().replace(/\s+/g, ' ')
  const answer2 = state.a2.trim().replace(/\s+/g, ' ')

  for (const question of [question1, question2]) {
    if (!question || question.length < 2 || question.length > 64) {
      return { ok: false, message: '请选择或填写 2–64 字的密保问题' }
    }
  }
  if (question1.toLowerCase() === question2.toLowerCase()) {
    return { ok: false, message: '两个密保问题不能相同' }
  }
  for (const answer of [answer1, answer2]) {
    if (!answer || answer.length < 2 || answer.length > 64) {
      return { ok: false, message: '每个密保答案需为 2–64 个字符' }
    }
  }
  return {
    ok: true,
    payload: [
      { question: question1, answer: answer1 },
      { question: question2, answer: answer2 },
    ],
  }
}
