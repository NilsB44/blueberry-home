import assert from 'node:assert/strict';
import { test } from 'node:test';
import { perWeek, weekly, withEntry } from '../src/lib/earn.ts';

const log = [
	{ day: '2026-12-01', earnapp: 1, honeygain: 0.5 },
	{ day: '2026-12-08', earnapp: 3.5, honeygain: 1.5 },
	{ day: '2026-12-22', earnapp: 6.5, honeygain: 2.5 }
];

test('the weekly average runs from the first total to the last', () => {
	assert.equal(weekly(log, 'earnapp'), (5.5 / 21) * 7);
	assert.equal(weekly(log, 'honeygain'), (2 / 21) * 7);
	assert.equal(weekly(log.slice(0, 1), 'earnapp'), null);
});

test('each period is scaled to a week, however long it was', () => {
	assert.deepEqual(perWeek(log, 'earnapp'), [null, 2.5, 1.5]);
});

test('a second entry on a day replaces the first, and the log stays in order', () => {
	const next = withEntry(log, { day: '2026-12-08', earnapp: 4, honeygain: 2 });
	assert.equal(next.length, 3);
	assert.equal(next[1].earnapp, 4);
	assert.deepEqual(
		withEntry(log, { day: '2026-11-30', earnapp: 0, honeygain: 0 }).map((x) => x.day),
		['2026-11-30', '2026-12-01', '2026-12-08', '2026-12-22']
	);
});
