import assert from 'node:assert/strict'
import { test } from 'node:test'
import { mayRepeat, reach } from '../src/reach.ts'

const breaking = (times: number) => {
  const line = { sent: 0, send: async () => { if (line.sent++ < times) throw new TypeError('Failed to fetch'); return new Response('{}') } }
  return line
}

test('a broken connection is tried again where twice does no harm', async () => {
  const line = breaking(3)
  assert.equal((await reach(line.send, true, 0)).status, 200)
  assert.equal(line.sent, 4)
})

test('it gives up after the fourth time', async () => {
  const line = breaking(9)
  await assert.rejects(reach(line.send, true, 0), TypeError)
  assert.equal(line.sent, 4)
})

test('a message or a change on the desk is never sent twice', async () => {
  for (const path of ['/api/chat/c1/messages', '/api/chat/c1/skip-wait', '/api/desk/conversations/c1/write', '/api/desk/conversations/c1/reply', '/api/desk/pilot'])
    assert.equal(mayRepeat(path, 'POST'), false, path)
  const line = breaking(1)
  await assert.rejects(reach(line.send, false, 0), TypeError)
  assert.equal(line.sent, 1)
})

test('reading, signing in and starting a test chat may be repeated', () => {
  assert.ok(mayRepeat('/api/desk/parcels', 'GET') && mayRepeat('/api/login', 'POST') && mayRepeat('/api/try', 'POST'))
})
