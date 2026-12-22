import test from 'node:test'
import assert from 'node:assert/strict'
import {
  getDefaultRequestDirection,
  getRequestDirections,
} from './rideDirections.js'

test('one-way rides offer only the published direction even with stale seat counts', () => {
  assert.deepEqual(
    getRequestDirections({
      direction: 'outbound',
      seats_outbound: 2,
      seats_return: 3,
    }),
    ['outbound'],
  )
  assert.deepEqual(
    getRequestDirections({
      direction: 'return',
      seats_outbound: 2,
      seats_return: 3,
    }),
    ['return'],
  )
})

test('round trips allow each leg separately or both together', () => {
  const ride = { direction: 'both', seats_outbound: 2, seats_return: 3 }
  assert.deepEqual(getRequestDirections(ride), ['outbound', 'return', 'both'])
  assert.equal(getDefaultRequestDirection(ride), 'both')
})

test('a full leg excludes that leg and a request for both', () => {
  const returning = { direction: 'both', seats_outbound: 0, seats_return: 2 }
  const outbound = { direction: 'both', seats_outbound: 2, seats_return: 0 }
  assert.deepEqual(getRequestDirections(returning), ['return'])
  assert.equal(getDefaultRequestDirection(returning), 'return')
  assert.deepEqual(getRequestDirections(outbound), ['outbound'])
  assert.equal(getDefaultRequestDirection(outbound), 'outbound')
})

test('full or unrecognized rides cannot be requested', () => {
  for (const direction of ['outbound', 'return', 'both', 'unknown']) {
    const ride = { direction, seats_outbound: 0, seats_return: 0 }
    assert.deepEqual(getRequestDirections(ride), [])
    assert.equal(getDefaultRequestDirection(ride), '')
  }
  assert.deepEqual(
    getRequestDirections({
      direction: 'unknown',
      seats_outbound: 2,
      seats_return: 2,
    }),
    [],
  )
})

test('selecting another ride derives a new direction from that ride', () => {
  assert.equal(
    getDefaultRequestDirection({
      direction: 'outbound',
      seats_outbound: 1,
      seats_return: 0,
    }),
    'outbound',
  )
  assert.equal(
    getDefaultRequestDirection({
      direction: 'return',
      seats_outbound: 0,
      seats_return: 1,
    }),
    'return',
  )
})
