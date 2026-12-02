import assert from 'node:assert/strict';
import { test } from 'node:test';
import { addImport, addManual, byMonth, byProfile, byWeekday, empty, funnel, parseHinge, parseTinder, pick, rates, sum, type DateEntry } from '../src/lib/dating.ts';

const TINDER = {
	Usage: {
		app_opens: { '2026-11-02': 3, '2026-11-03': 0 },
		swipes_likes: { '2026-11-02': 20, '2026-11-03': 10 },
		swipes_passes: { '2026-11-02': 30 },
		matches: { '2026-11-02': 2, '2026-11-03': 1 },
		messages_sent: { '2026-11-03': 4 },
		messages_received: { '2026-11-03': 5 },
		advertising_id: { '2026-11-02': 'abc' }
	},
	Messages: [
		{ match_id: 'Match 1', messages: [{ message: 'hey', sent_date: 'Tue, 03 Nov 2026' }, { sent_date: '2026-11-03T20:00:00' }] },
		{ match_id: 'Match 2', messages: [] }
	]
};

test('reads Tinder usage counts and keeps no message text', () => {
	const days = parseTinder(TINDER);
	assert.deepEqual(days.get('2026-11-02'), { opens: 3, likes: 20, passes: 30, matches: 2 });
	assert.deepEqual(days.get('2026-11-03'), { likes: 10, matches: 1, sent: 4, received: 5, convos: 1 });
	assert.ok(!JSON.stringify([...days]).includes('hey'));
	assert.throws(() => parseTinder({ User: {} }), /Usage/);
});

test('reads Hinge likes, matches and the messages you sent', () => {
	const days = parseHinge([
		{
			like: [{ timestamp: '2026-11-02 18:00:00', comment: 'nice' }],
			match: [{ timestamp: '2026-11-03 09:00:00' }],
			chats: [{ body: 'hi', timestamp: '2026-11-03 10:00:00' }, { body: 'x', timestamp: '2026-11-04 10:00:00' }]
		},
		{ like: [{ timestamp: '2026-11-02 19:00:00' }] }
	]);
	assert.deepEqual(days.get('2026-11-02'), { likes: 2 });
	assert.deepEqual(days.get('2026-11-03'), { matches: 1, sent: 1, convos: 1 });
	assert.deepEqual(days.get('2026-11-04'), { sent: 1 });
	assert.throws(() => parseHinge({}), /list/);
});

test('an import replaces its range, typed-in days included, and keeps days outside it', () => {
	const d = empty();
	addManual(d, 'tinder', '2026-11-02', { likes: 5 });
	addManual(d, 'tinder', '2026-12-01', { likes: 7 });
	addManual(d, 'tinder', '2026-12-01', { likes: 1, matches: 1 });
	addManual(d, 'hinge', '2026-11-02', { likes: 4 });
	const r = addImport(d, 'tinder', parseTinder(TINDER), '2026-12-02');
	assert.deepEqual(r, { from: '2026-11-02', to: '2026-11-03', days: 2 });
	assert.equal(sum(pick(d.days, { app: 'tinder', from: '' })).likes, 38);
	assert.equal(sum(pick(d.days, { app: 'all', from: '' })).likes, 42);
	assert.deepEqual(d.days.find((x) => x.day === '2026-12-01'), { app: 'tinder', day: '2026-12-01', manual: true, likes: 8, matches: 1 });
	assert.equal(d.imports.length, 1);
	// Importing the same export again changes nothing.
	addImport(d, 'tinder', parseTinder(TINDER));
	assert.equal(sum(d.days).likes, 42);
});

const date = (nth: number): DateEntry => ({ day: '2026-11-10', app: 'tinder', who: 'A', nth, rating: null, cost: 0, notes: '' });

test('rates and the funnel from likes to second dates', () => {
	const t = sum([{ app: 'tinder', day: '2026-11-02', likes: 40, passes: 60, matches: 4, convos: 2, sent: 10, received: 5 }]);
	const dates = [date(1), date(1), date(2)];
	const r = rates(t, dates);
	assert.equal(r.likeShare, 0.4);
	assert.equal(r.matchRate, 0.1);
	assert.equal(r.dateRate, 0.5);
	assert.equal(r.secondRate, 0.5);
	assert.equal(rates(sum([]), []).matchRate, null);
	assert.deepEqual(
		funnel(t, dates).map((s) => [s.n, s.of]),
		[[40, null], [4, 0.1], [2, 0.5], [2, 1], [1, 0.5]]
	);
});

test('groups by month and weekday', () => {
	const d = empty();
	addImport(d, 'tinder', parseTinder(TINDER));
	addManual(d, 'tinder', '2026-12-07', { likes: 10, matches: 5 });
	assert.deepEqual(byMonth(d.days).map((m) => [m.month, m.likes]), [['2026-11', 30], ['2026-12', 10]]);
	const w = byWeekday(d.days);
	// 2 Nov and 7 Dec 2026 are Mondays.
	assert.deepEqual([w[0].likes, w[0].matches, w[0].rate], [30, 7, 7 / 30]);
});

test('each profile version counts until the next one for the same app', () => {
	const d = empty();
	addImport(d, 'tinder', parseTinder(TINDER));
	const p = { photos: [], bio: '', notes: '' };
	d.profiles = [
		{ app: 'tinder', since: '2026-11-01', ...p },
		{ app: 'tinder', since: '2026-11-03', ...p },
		{ app: 'hinge', since: '2026-11-02', ...p }
	];
	const v = byProfile(d);
	assert.deepEqual(v.map((x) => [x.profile.since, x.profile.app, x.likes, x.until]), [
		['2026-11-03', 'tinder', 10, null],
		['2026-11-02', 'hinge', 0, null],
		['2026-11-01', 'tinder', 20, '2026-11-03']
	]);
	assert.equal(v[2].matchRate, 0.1);
});
