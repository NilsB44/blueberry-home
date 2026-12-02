// Run with `npm test` (Node strips the types; no test framework needed).
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { current, netWorth, historyOf, label, paydays, pick, progress, project, rebase, record, span, type Account, type Economy, type Goal, type Growth } from '../src/lib/economy.ts';

test('counts each 25th after the day the balance was entered', () => {
	assert.equal(paydays('2026-11-17', '2026-11-24'), 0);
	assert.equal(paydays('2026-11-17', '2026-11-25'), 1);
	assert.equal(paydays('2026-11-17', '2026-12-24'), 1);
	assert.equal(paydays('2026-11-17', '2026-12-25'), 2);
});

test('a balance entered on the 25th already holds that saving', () => {
	assert.equal(paydays('2026-11-25', '2026-11-25'), 0);
	assert.equal(paydays('2026-11-25', '2026-12-24'), 0);
	assert.equal(paydays('2026-11-25', '2026-12-25'), 1);
	assert.equal(paydays('2026-11-26', '2026-12-25'), 1);
});

test('crosses years and never goes negative', () => {
	assert.equal(paydays('2026-12-20', '2027-01-25'), 2);
	assert.equal(paydays('2026-11-17', '2027-11-17'), 12);
	assert.equal(paydays('2026-12-01', '2026-11-01'), 0);
});

test('adds the monthly saving to the balance, and takes it off loans, but not for old accounts', () => {
	const fund: Account = { name: 'Index', kind: 'investment', balance: 1000, monthly: 200, since: '2026-11-17' };
	assert.equal(current(fund, '2027-01-25'), 1600);
	assert.equal(current({ ...fund, since: null }, '2027-01-25'), 1000);
	assert.equal(current({ ...fund, kind: 'loan' }, '2027-01-25'), 400);
	const loan: Account = { name: 'Mortgage', kind: 'loan', balance: 500 };
	assert.equal(netWorth([fund, loan]), current(fund) - 500);
});

test('rebase keeps the savings so far, so a new amount only counts from today', () => {
	const fund: Account = { name: 'Index', kind: 'investment', balance: 1000, monthly: 200, since: '2026-11-17' };
	rebase(fund, '2026-12-26');
	fund.monthly = 500;
	assert.deepEqual([fund.balance, fund.since], [1400, '2026-12-26']);
	assert.equal(current(fund, '2027-01-25'), 1900);
});

const fund: Account = { name: 'Avanza', kind: 'investment', balance: 50_000, monthly: 2000, since: '2026-12-02' };
const cash: Account = { name: 'Savings', kind: 'cash', balance: 30_000, monthly: 1000, since: '2026-12-02' };
const loan: Account = { name: 'CSN', kind: 'loan', balance: 10_000 };
const zero: Growth = { return_pct: 0, dividend_pct: 3 };

test('investment goals count only investments; net worth counts everything', () => {
	const today = '2026-12-02';
	const inv = project({ name: '', kind: 'investments', target: 60_000 }, [fund, cash, loan], zero, today);
	assert.deepEqual([inv.points[0], inv.points[1], inv.reached], [50_000, 52_000, 5]);
	const nw = project({ name: '', kind: 'net_worth', target: 100_000 }, [fund, cash, loan], zero, today);
	assert.deepEqual([nw.points[0], nw.points[1], nw.reached], [70_000, 73_000, 10]);
});

test('the yearly return compounds monthly and grows investments, not cash', () => {
	const g: Growth = { return_pct: 7, dividend_pct: 0 };
	const lump = { ...fund, monthly: 0 };
	const { points } = project({ name: '', kind: 'net_worth', target: 1e9 }, [lump, { ...cash, monthly: 0 }], g, '2026-12-02', 1);
	assert.ok(Math.abs(points[12] - (50_000 * 1.07 + 30_000)) < 0.01);
});

test('a dividend goal is investments times the yield', () => {
	const goal: Goal = { name: '', kind: 'dividends', target: 1500 };
	const r = project(goal, [fund, cash], zero, '2026-12-02');
	assert.equal(r.points[0], 1500);
	assert.equal(r.reached, 0);
	assert.equal(project({ ...goal, target: 1560 }, [fund], zero, '2026-12-02').reached, 1);
});

test('a goal out of reach has no date', () => {
	const r = project({ name: '', kind: 'investments', target: 1e9 }, [{ ...fund, monthly: 0 }], zero, '2026-12-02', 2);
	assert.equal(r.reached, null);
	assert.equal(r.points.length, 25);
});

test('spans read as years and months', () => {
	assert.equal(span(0), 'now');
	assert.equal(span(5), '5 months');
	assert.equal(span(12), '1 year');
	assert.equal(span(28), '2 years 4 months');
});

test('a loan shrinks by its monthly payoff, never below zero', () => {
	const csn: Account = { name: 'CSN', kind: 'loan', balance: 1000, monthly: 400, since: '2026-11-17' };
	assert.equal(current(csn, '2026-12-25'), 200);
	assert.equal(current(csn, '2027-01-25'), 0);
	assert.equal(netWorth([csn]), -current(csn));
});

test('a debt goal is reached when every loan is paid off', () => {
	const home: Account = { name: 'Home', kind: 'loan', balance: 10_000, monthly: 1000, since: '2026-12-02' };
	const csn: Account = { name: 'CSN', kind: 'loan', balance: 3000, monthly: 1000, since: '2026-12-02' };
	const goal: Goal = { name: 'Debt free', kind: 'debt', target: 0, start: 13_000 };
	const r = project(goal, [home, csn, fund], zero, '2026-12-02');
	assert.deepEqual([r.points[0], r.points[1], r.points[4], r.reached], [13_000, 11_000, 6000, 10]);
	// Paying off loans raises net worth.
	const nw = project({ name: '', kind: 'net_worth', target: 1e9 }, [csn], zero, '2026-12-02', 1);
	assert.deepEqual(nw.points.slice(0, 5), [-3000, -2000, -1000, 0, 0]);
});

test('debt progress counts from what was owed when the goal was set', () => {
	const goal: Goal = { name: '', kind: 'debt', target: 0, start: 200 };
	assert.equal(progress(goal, 150), 0.25);
	assert.equal(progress(goal, 0), 1);
	assert.equal(progress({ ...goal, start: null }, 150), 0);
	assert.equal(progress({ name: '', kind: 'investments', target: 200 }, 50), 0.25);
});

test('history keeps one note a month, the latest', () => {
	const e = { accounts: [fund, cash], history: [], growth: zero } as unknown as Economy;
	assert.equal(record(e, '2026-12-02'), true);
	assert.equal(record(e, '2026-12-03'), false);
	assert.equal(record(e, '2026-12-26'), true);
	assert.equal(record(e, '2027-01-02'), true);
	assert.deepEqual(
		e.history.map((h) => [h.month, h.balances.Avanza]),
		[
			['2026-12', 52_000],
			['2027-01', 52_000]
		]
	);
	const dividends: Goal = { name: '', kind: 'dividends', target: 1 };
	assert.deepEqual(historyOf(dividends, e).map((h) => h.value), [1560, 1560]);
	const savings: Goal = { name: '', kind: 'net_worth', target: 1, accounts: ['Savings'] };
	assert.deepEqual(historyOf(savings, e).map((h) => h.value), [31_000, 31_000]);
});

test('a goal counts the accounts it names, or else all of them', () => {
	const goal: Goal = { name: '', kind: 'net_worth', target: 1e9, accounts: ['Savings', 'CSN'] };
	assert.equal(project(goal, [fund, cash, loan], zero, '2026-12-02').points[0], 20_000);
	assert.equal(project({ ...goal, accounts: [] }, [fund, cash, loan], zero, '2026-12-02').points[0], 70_000);
	assert.deepEqual(pick({ ...goal, kind: 'debt', accounts: [] }, [fund, loan]), [loan]);
	// Goals from before accounts could be chosen count investments.
	assert.deepEqual(pick({ ...goal, kind: 'investments', accounts: [] }, [fund, cash]), [fund]);
});

test('every goal has a label, old kinds too', () => {
	assert.equal(label({ name: 'Avanza 100k', kind: 'net_worth', target: 1 }), 'Avanza 100k');
	assert.equal(label({ name: '', kind: 'debt', target: 0 }), 'Loans owed');
	assert.equal(label({ name: '', kind: 'investments', target: 1 }), 'Investments');
});
