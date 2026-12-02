// Run with `npm test` (Node strips the types; no test framework needed).
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { updateStatus, type Deploys } from '../src/lib/network.ts';

const PRESSED = '2026-12-02T20:19:00Z';
const at = (iso: string) => new Date(iso).getTime();
const deploys = (over: Partial<Deploys>): Deploys => ({
	versions: 1,
	recent: [{ at: '2026-12-02T19:30:00Z', commit: '0f44dee', subject: 'Old' }],
	checked_at: '2026-12-02T19:30:00Z',
	requested_at: PRESSED,
	...over
});

test('nothing to show before the first press', () => {
	assert.equal(updateStatus(deploys({ requested_at: null }), at(PRESSED)), null);
});

test('runs with a bar that moves but never reaches the end on its own', () => {
	assert.deepEqual(updateStatus(deploys({}), at('2026-12-02T20:24:00Z')), { state: 'running', progress: 0.5 });
	assert.deepEqual(updateStatus(deploys({}), at('2026-12-02T20:45:00Z')), { state: 'running', progress: 0.95 });
});

test('says which version it updated to, or that it was already up to date', () => {
	const fresh = { at: '2026-12-02T20:27:00Z', commit: '0660a54', subject: 'New' };
	const updated = updateStatus(deploys({ recent: [fresh], checked_at: fresh.at }), at('2026-12-02T20:30:00Z'));
	assert.deepEqual(updated, { state: 'done', latest: fresh, fresh: true });
	const same = updateStatus(deploys({ checked_at: '2026-12-02T20:25:00Z' }), at('2026-12-02T20:30:00Z'));
	assert.equal(same?.state === 'done' && same.fresh, false);
	// The confirmation goes away after an hour.
	assert.equal(updateStatus(deploys({ checked_at: '2026-12-02T20:25:00Z' }), at('2026-12-02T21:20:00Z')), null);
});

test('calls it stuck after half an hour without finishing', () => {
	assert.deepEqual(updateStatus(deploys({}), at('2026-12-02T20:50:00Z')), { state: 'stuck' });
});
