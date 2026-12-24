// What the public page says by itself, and what it offers to say. Run with: npm test (needs Node 22.18 or newer)
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { EXAMPLES, NO_REPLY } from '../src/examples.ts'
import { suggestions, withDays } from '../src/replies.ts'

const LANGUAGES = ['en', 'hinglish', 'hi', 'ta']
const OPEN = { stopped: false, returned: false, slot: '' }

test('a customer who stays silent is not sent as a message', () => {
  for (const language of LANGUAGES) assert.equal(withDays(NO_REPLY, language), NO_REPLY)
  assert.ok(EXAMPLES.some((example) => example.steps.includes(NO_REPLY)))
})

test('the days are filled in, and only a line that starts with a day gets a capital', () => {
  for (const { steps, language } of EXAMPLES) for (const step of steps) assert.doesNotMatch(withDays(step, language), /[{}]/)
  assert.match(withDays('{1} evening', 'en'), /^(Tomorrow|Monday) evening$/)
  assert.match(withDays('Fine, bring it {1} morning', 'en'), /^Fine, bring it (tomorrow|Monday) morning$/)
})

test('suggested replies fit what has already happened', () => {
  const offered = (settled: object) => suggestions('', 'CUSTOMER_NOT_REACHABLE', 'en', false, { ...OPEN, ...settled })
  assert.ok(offered({ slot: 'evening' }).includes('Change it to the morning'))
  assert.ok(offered({ slot: 'morning' }).includes('Change it to the evening'))
  assert.deepEqual(offered({ stopped: true }), ['Hello?', 'START'])
  assert.ok(!offered({ returned: true }).some((line) => line.startsWith('Change it to')))
})

test('every suggestion exists in all four languages', () => {
  for (const asking of ['', 'when', 'confirm', 'address', 'house', 'pincode', 'return'])
    for (const settled of [OPEN, { ...OPEN, stopped: true }, { ...OPEN, returned: true }]) {
      const all = LANGUAGES.map((language) => suggestions(asking, 'CUSTOMER_REFUSED', language, false, settled))
      assert.equal(new Set(all.map((lines) => lines.length)).size, 1)
      assert.ok(all.flat().every(Boolean))
    }
})
