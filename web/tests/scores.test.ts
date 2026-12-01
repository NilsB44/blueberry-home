import assert from 'node:assert/strict';
import { test } from 'node:test';
import { qualifies, type Entry } from '../src/lib/scores/scores.ts';

const entry = (score: number, tiebreak = 0): Entry => ({ name: 'x', score, tiebreak, mine: false });
const full = Array.from({ length: 10 }, (_, i) => entry(100 - i * 10, 50));

test('any score above zero makes a board with room left', () => {
	assert.equal(qualifies([], 1), true);
	assert.equal(qualifies(full.slice(0, 9), 1), true);
	assert.equal(qualifies([], 0), false);
});

test('a full board needs a better score than its last one', () => {
	assert.equal(qualifies(full, 11), true);
	assert.equal(qualifies(full, 10), false);
	assert.equal(qualifies(full, 9), false);
});

test('the tiebreak settles an equal score, and a full tie stays out', () => {
	assert.equal(qualifies(full, 10, 51), true);
	assert.equal(qualifies(full, 10, 50), false);
});
