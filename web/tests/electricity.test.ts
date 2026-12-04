import assert from 'node:assert/strict';
import { test } from 'node:test';
import { slotAt, slotSpan, type Slot } from '../src/lib/electricity.ts';

const day = (step: number): Slot[] =>
	Array.from({ length: (24 * 60) / step }, (_, i) => {
		const m = i * step;
		const hh = String(Math.floor(m / 60)).padStart(2, '0');
		const mm = String(m % 60).padStart(2, '0');
		return { start: `2026-12-04T${hh}:${mm}:00+01:00`, sek: i / 100 };
	});

test('an hourly slot runs to the next hour, and the last one to midnight', () => {
	assert.equal(slotSpan(day(60), 14), '14:00–15:00');
	assert.equal(slotSpan(day(60), 23), '23:00–00:00');
});

test('a quarter-hour slot runs 15 minutes', () => {
	assert.equal(slotSpan(day(15), 57), '14:15–14:30');
});

test('the point picks the bar under it, kept inside the chart', () => {
	assert.equal(slotAt(0, 24), 0);
	assert.equal(slotAt(0.5, 24), 12);
	assert.equal(slotAt(1, 24), 23);
	assert.equal(slotAt(-0.1, 24), 0);
});
