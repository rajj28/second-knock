// Where the rows of the desk stand when the list refreshes. Run with: npm test
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { keepPlaces } from '../src/order.ts'

const rows = (...ids: string[]) => ids.map((ndr_id) => ({ ndr_id }))

test('with nobody on the list, it has the order of the server', () => {
  assert.deepEqual(keepPlaces(rows('4102', '7318'), []), rows('4102', '7318'))
})

test('while someone is on the list, rows stay and new ones come below', () => {
  assert.deepEqual(keepPlaces(rows('4102', '7318', '5000'), ['5000', '7318']), rows('5000', '7318', '4102'))
  assert.deepEqual(keepPlaces(rows('4102'), ['7318', '4102']), rows('4102'))
})
