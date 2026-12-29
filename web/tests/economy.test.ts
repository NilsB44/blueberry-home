// Run with `npm test` (Node strips the types; no test framework needed).
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { counted, trend, byAccount, logoDomain, missing, current, netWorth, historyOf, label, paydays, pick, short, soonest, easiest, lifeProgress, pace, goodreadsId, countShelf, complete, type LifeGoal, priceOn, progress, project, rebase, record, span, syncAccounts, heldValue, costOf, sortHoldings, shareHistory, currencyOf, pieces, slices, autoTags, monthlyChange, dividendYield, toLookUp, valueHistory, valueOf, addShares, type Account, type Economy, type Goal, type Growth, type Holding, type Prices } from '../src/lib/economy.ts';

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

const VOLVO: Holding = { name: 'Volvo', epic: 'V', quantity: 100, gav: 250, fx_epic: '', scale: 1, account: 'ISK', alert_pct: 0, alert_days: 7 };
const BTC: Holding = { name: 'Bitcoin', epic: 'B', quantity: 0.1, gav: 60000, fx_epic: 'USD', scale: 1, account: 'ISK', alert_pct: 10, alert_days: 7 };
const PRICES: Prices = {
	V: { '2026-12-01': 270, '2026-12-02': 280 },
	B: { '2026-12-02': 90000 },
	USD: { '2026-12-01': 10.5, '2026-12-02': 11 }
};

test('values a holding from its price, converted to SEK and scaled', () => {
	assert.equal(valueOf(VOLVO, PRICES), 28000);
	assert.equal(valueOf(VOLVO, PRICES, '2026-12-01'), 27000);
	assert.equal(valueOf(BTC, PRICES), 99000);
	assert.equal(valueOf({ ...VOLVO, scale: 0.01 }, PRICES), 280);
	// No price yet, or none for its currency.
	assert.equal(valueOf(BTC, PRICES, '2026-12-01'), null);
	assert.equal(valueOf({ ...BTC, fx_epic: 'EUR' }, PRICES), null);
	assert.equal(priceOn(PRICES, 'V', '2026-11-30'), null);
});

test('what was paid is the GAV per share, converted at today\'s rate; unknown without a GAV or rate', () => {
	assert.equal(costOf(VOLVO, PRICES), 25000);
	// 0.1 coins at 60 000 USD, at 11 SEK per USD.
	assert.equal(costOf(BTC, PRICES), 66000);
	assert.equal(costOf({ ...VOLVO, gav: 0 }, PRICES), null);
	assert.equal(costOf({ ...BTC, fx_epic: 'EUR' }, PRICES), null);
	assert.equal(currencyOf(VOLVO), 'SEK');
	assert.equal(currencyOf({ ...VOLVO, fx_epic: 'CS.D.EURSEK.CFD.IP' }), 'EUR');
	assert.equal(currencyOf(BTC), 'other');
});

test('sorts holdings by value by default, those with nothing to sort by last', () => {
	const list = [VOLVO, BTC, { ...VOLVO, name: 'Atlas', found: { symbol: 'A', name: '', type: '', sector: '', dividend_pct: 3, month: '' } }].map((h, i) => ({ h, i }));
	const order = (by: Parameters<typeof sortHoldings>[1], value: (number | null)[], cost: (number | null)[]) =>
		sortHoldings(list, by, value, cost).map((x) => x.i);
	assert.deepEqual(order('value', [28000, 99000, null], [25000, 66000, null]), [1, 0, 2]);
	assert.deepEqual(order('gain', [28000, 99000, 500], [25000, 66000, null]), [1, 0, 2]);
	assert.deepEqual(order('gain_pct', [28000, 99000, 500], [20000, 90000, 1000]), [0, 1, 2]);
	assert.deepEqual(order('dividend', [1, 1, 1], [null, null, null]), [2, 0, 1]);
	assert.deepEqual(order('name', [1, 1, 1], [null, null, null]), [2, 1, 0]);
});

test('each month notes what everything is in, and shares over time come from those notes', () => {
	const e = {
		accounts: [
			{ name: 'ISK', kind: 'investment', balance: 30000, since: '2026-12-02' },
			{ name: 'Loan', kind: 'loan', balance: 5000 }
		],
		holdings: [{ ...VOLVO, account: 'ISK' }],
		// Noted before splits were kept: each account is one part, loans left out.
		history: [{ month: '2026-11', balances: { ISK: 20000, Gone: 20000, Loan: 5000 } }]
	} as unknown as Economy;
	record(e, '2026-12-02', PRICES);
	assert.deepEqual(e.history[1].pieces!.map((p) => [p.name, p.type, p.value]), [
		['Volvo', 'Stock', 28000],
		['ISK: the rest', 'Other', 2000]
	]);
	// A note without prices keeps the month's split.
	record(e, '2026-12-03');
	assert.equal(e.history[1].pieces!.length, 2);
	const all = () => true;
	assert.deepEqual(shareHistory(e, all, 'type', ['Stock', 'Other']), [
		{ month: '2026-11', shares: { Stock: 0, Other: 1 } },
		{ month: '2026-12', shares: { Stock: 0.9333333333333333, Other: 0.06666666666666667 } }
	]);
	assert.deepEqual(shareHistory(e, all, 'account', ['ISK']).map((m) => m.shares.ISK), [0.5, 1]);
	assert.deepEqual(shareHistory(e, (p) => p.account === 'None', 'type', ['Stock'])[0].shares, { Stock: null });
});

test('history counts only days with a price for every holding', () => {
	assert.deepEqual(valueHistory([VOLVO, BTC], PRICES), [{ day: '2026-12-02', value: 127000 }]);
	assert.deepEqual(valueHistory([VOLVO], PRICES).map((p) => p.value), [27000, 28000]);
});

test('accounts that holdings name take their value', () => {
	const e = {
		accounts: [
			{ name: 'ISK', kind: 'investment', balance: 1, monthly: 500, since: '2026-11-01' },
			{ name: 'Savings', kind: 'cash', balance: 5 }
		],
		holdings: [VOLVO, BTC]
	} as Economy;
	assert.equal(syncAccounts(e, PRICES, '2026-12-02'), true);
	// The holdings plus the saving of 25 November.
	assert.equal(e.accounts[0].balance, 127500);
	assert.equal(e.accounts[0].since, '2026-12-02');
	assert.equal(e.accounts[1].balance, 5);
	assert.equal(syncAccounts(e, PRICES, '2026-12-02'), false);
	// A missing price leaves the balance as it was.
	assert.equal(syncAccounts(e, { V: PRICES.V }, '2026-12-03'), false);
});

test('a holding added to an account breaks down its balance instead of adding to it', () => {
	const e = { accounts: [{ name: 'Avanza', kind: 'investment', balance: 40000, since: '2026-12-02', rest: null }], holdings: [{ ...VOLVO, account: 'Avanza' }] } as Economy;
	assert.equal(syncAccounts(e, PRICES, '2026-12-02'), true);
	assert.equal(e.accounts[0].balance, 40000);
	assert.equal(e.accounts[0].rest, 12000);
	// Then it follows the holding's price.
	syncAccounts(e, { V: { '2026-12-03': 290 } }, '2026-12-03');
	assert.equal(e.accounts[0].balance, 41000);
	// Waits while a holding has no price yet.
	const later = { accounts: [{ name: 'Avanza', kind: 'investment', balance: 40000, rest: null }], holdings: [{ ...BTC, account: 'Avanza' }] } as Economy;
	assert.equal(syncAccounts(later, { V: PRICES.V }, '2026-12-02'), false);
	assert.equal(later.accounts[0].rest, null);
});

test('the monthly saving still lands on the 25th in an account that follows its holdings', () => {
	const e = { accounts: [{ name: 'Avanza', kind: 'investment', balance: 33000, monthly: 5000, since: '2026-12-24', rest: 5000 }], holdings: [{ ...VOLVO, account: 'Avanza' }] } as Economy;
	assert.equal(syncAccounts(e, PRICES, '2026-12-24'), false);
	assert.equal(syncAccounts(e, PRICES, '2026-12-25'), true);
	assert.equal(e.accounts[0].rest, 10000);
	assert.equal(e.accounts[0].balance, 38000);
	// Counted once, not again on the next sync.
	assert.equal(syncAccounts(e, PRICES, '2026-12-26'), true);
	assert.equal(e.accounts[0].balance, 38000);
	assert.equal(syncAccounts(e, PRICES, '2026-12-26'), false);
});

test('a fund valued by hand, and the rest of an account that follows its holdings', () => {
	const fund: Holding = { ...VOLVO, name: 'Index fund', epic: '', value: 50000, account: 'ISK' };
	assert.equal(valueOf(fund, PRICES), 50000);
	assert.equal(valueOf({ ...fund, value: 0 }, PRICES), null);
	// Without a value it is priced from Yahoo once its symbol is found.
	assert.deepEqual(missing({ ...fund, value: 0 }), []);
	assert.deepEqual(missing(fund), []);
	const e = { accounts: [{ name: 'ISK', kind: 'investment', balance: 0, rest: 2000 }], holdings: [{ ...VOLVO, account: 'ISK' }, fund] } as Economy;
	assert.equal(heldValue(e, 'ISK', PRICES), 78000);
	syncAccounts(e, PRICES, '2026-12-02');
	assert.equal(e.accounts[0].balance, 80000);
});

test('splits everything owned by account, type, sector and region, loans left out', () => {
	const e = {
		accounts: [
			{ name: 'ISK', kind: 'investment', balance: 30000, type: 'Cash' },
			{ name: 'OKX', kind: 'investment', balance: 10000, type: 'Crypto', region: 'Global' },
			{ name: 'Bank', kind: 'cash', balance: 0 },
			{ name: 'CSN', kind: 'loan', balance: 99000 }
		],
		holdings: [{ ...VOLVO, account: 'ISK', sector: 'Industrials', region: 'Sweden' }]
	} as Economy;
	const list = pieces(e, PRICES, '2026-12-02');
	assert.deepEqual(
		list.map((p) => [p.name, p.account, p.value, p.type, p.sector, p.region]),
		[
			['Volvo', 'ISK', 28000, 'Stock', 'Industrials', 'Sweden'],
			['ISK: the rest', 'ISK', 2000, 'Cash', 'Not set', 'Not set'],
			['OKX', 'OKX', 10000, 'Crypto', 'Not set', 'Global']
		]
	);
	const byType = slices(list, 'type');
	assert.deepEqual(byType.map((s) => [s.label, s.value, s.share]), [['Stock', 28000, 0.7], ['Crypto', 10000, 0.25], ['Cash', 2000, 0.05]]);
	const two = slices(list, 'name', 2);
	assert.deepEqual(two.map((s) => [s.label, s.value]), [['Volvo', 28000], ['Other', 12000]]);
});

test('a balance below zero, like a loan alone, counts from where it started', () => {
	const goal: Goal = { name: '', kind: 'net_worth', target: 0, accounts: ['CSN'], start: -300_000 };
	assert.equal(progress(goal, -300_000), 0);
	assert.equal(progress(goal, -75_000), 0.75);
	assert.equal(progress(goal, 0), 1);
	assert.equal(progress({ ...goal, start: null }, -300_000), 0);
	// Savings still count from zero.
	assert.equal(progress({ name: '', kind: 'net_worth', target: 100_000, start: 50_000 }, 60_000), 0.6);
});

test('goals sort soonest first, unreachable last', () => {
	assert.deepEqual([null, 12, 0, 3, null].sort(soonest), [0, 3, 12, null, null]);
});

test('goals sort easiest first: most done, then soonest', () => {
	const goals = [
		{ done: 0.01, reached: 300 },
		{ done: 0.99, reached: 1 },
		{ done: 0.4, reached: null },
		{ done: 0.4, reached: 20 }
	];
	assert.deepEqual(goals.sort(easiest), [
		{ done: 0.99, reached: 1 },
		{ done: 0.4, reached: 20 },
		{ done: 0.4, reached: null },
		{ done: 0.01, reached: 300 }
	]);
});

test('chart amounts are short', () => {
	assert.equal(short(100_000), '100K kr');
	assert.equal(short(1_234_567), '1.2M kr');
	assert.equal(short(-2_180_000), '-2.2M kr');
});

const life = (over: Partial<LifeGoal>): LifeGoal => ({
	name: 'Read',
	area: 'reading',
	done: 0,
	target: 20,
	unit: 'books',
	steps: [],
	added: '2026-12-01',
	deadline: null,
	...over
});

test('a life goal counts towards its target, or its steps', () => {
	assert.equal(lifeProgress(life({ done: 5 })), 0.25);
	assert.equal(lifeProgress(life({ done: 25 })), 1);
	const steps = [
		{ name: 'A1', done: true },
		{ name: 'A2', done: false }
	];
	assert.equal(lifeProgress(life({ done: 0, steps })), 0.5);
});

test('pace is what is left per week until the deadline', () => {
	assert.equal(pace(life({ done: 6 })), null);
	assert.deepEqual(pace(life({ done: 6, deadline: '2026-12-29' }), '2026-12-01'), { perWeek: 3.5, late: false });
	// Less than a week left still counts as one week.
	assert.deepEqual(pace(life({ done: 19, deadline: '2026-12-03' }), '2026-12-01'), { perWeek: 1, late: false });
	assert.equal(pace(life({ done: 6, deadline: '2026-11-01' }), '2026-12-01')!.late, true);
	assert.equal(pace(life({ done: 20, deadline: '2026-11-01' }), '2026-12-01'), null);
});

test('the Goodreads profile number comes from the link or the number', () => {
	assert.equal(goodreadsId('https://www.goodreads.com/user/show/12345678-jane-doe'), '12345678');
	assert.equal(goodreadsId('12345678'), '12345678');
	assert.equal(goodreadsId('https://example.com/'), null);
});

test('a Goodreads goal counts the books added to the shelf after it was set', () => {
	const g: LifeGoal = { name: 'Read 10', area: 'reading', done: 0, target: 10, unit: 'books', steps: [], added: '2026-12-02', deadline: null, goodreads: true };
	countShelf(g, ['Dune', 'Emma']);
	assert.deepEqual([g.done, g.seen], [0, ['Dune', 'Emma']]);
	countShelf(g, ['Sapiens', 'Atomic Habits', 'Dune', 'Emma']);
	assert.equal(g.done, 2);
});

test('a holding says what it still needs before it can be saved', () => {
	assert.deepEqual(missing(VOLVO), []);
	const empty: Holding = { name: ' ', epic: '', quantity: 0, gav: 0, fx_epic: '', scale: 1, account: '', alert_pct: 0, alert_days: 7 };
	assert.deepEqual(missing(empty), [
		'A name, like Cencora.',
		'How many you own, more than 0.'
	]);
	// A cleared number field is null: an empty GAV or alert counts as 0, an empty scale doesn't.
	const cleared = { ...VOLVO, gav: null, alert_pct: null, scale: null, alert_days: 400 } as unknown as Holding;
	assert.deepEqual(missing(cleared), ['A scale above 0 (normally 1).', 'Alert days from 1 to 365.']);
});

test('holdings are grouped by account, those without one last', () => {
	const loose = { ...VOLVO, account: '' };
	const avanza = { ...BTC, account: 'Avanza' };
	assert.deepEqual(byAccount([loose, VOLVO, avanza, BTC]), [
		['Avanza', [{ h: avanza, i: 2 }]],
		['ISK', [{ h: VOLVO, i: 1 }, { h: BTC, i: 3 }]],
		['', [{ h: loose, i: 0 }]]
	]);
});

test('an icon typed as a website shows its logo; an emoji stays an emoji', () => {
	assert.equal(logoDomain('avanza.se'), 'avanza.se');
	assert.equal(logoDomain(' https://www.Nordnet.se/se '), 'www.nordnet.se');
	assert.equal(logoDomain('📈'), null);
	assert.equal(logoDomain('localhost'), null);
	assert.equal(logoDomain(null), null);
});

test('a trend line fits its own range, negative values too', () => {
	assert.equal(trend([-300, -200, -100]), '0,95 150,50 300,5');
	assert.equal(trend([5, 5]), '0,95 300,95');
});

test('goals that reach 100% are marked completed once, on that day', () => {
	const e = {
		accounts: [{ name: 'Avanza', kind: 'investment', balance: 120_000 }],
		growth: { return_pct: 7, dividend_pct: 3 },
		goals: [
			{ name: 'Avanza 100k', kind: 'net_worth', target: 100_000, accounts: ['Avanza'], start: 0 },
			{ name: 'Avanza 1M', kind: 'net_worth', target: 1_000_000, accounts: ['Avanza'], start: 0 },
			{ name: 'Old', kind: 'net_worth', target: 1, accounts: [], start: 0, completed: '2025-01-01' }
		],
		life: [
			{ name: 'Spanish', area: 'learning', done: 0, target: 1, unit: '', steps: [{ name: 'A1', done: true }], added: '2026-01-01', deadline: null },
			{ name: 'Read', area: 'reading', done: 3, target: 10, unit: 'books', steps: [], added: '2026-01-01', deadline: null }
		]
	} as unknown as Economy;
	complete(e, '2026-12-02');
	assert.deepEqual(e.goals.map((g) => g.completed), ['2026-12-02', undefined, '2025-01-01']);
	assert.deepEqual(e.life.map((g) => g.completed), ['2026-12-02', undefined]);
});

test('works out a holding\'s type and region from its market and currency', () => {
	assert.deepEqual(autoTags(VOLVO), { type: 'Stock', sector: 'Not set', region: 'Sweden' });
	assert.equal(autoTags({ ...VOLVO, fx_epic: 'CS.D.USDSEK.CFD.IP' }).region, 'North America');
	assert.equal(autoTags({ ...VOLVO, fx_epic: 'X', fx_name: 'EUR/SEK' }).region, 'Europe');
	assert.deepEqual(autoTags({ ...VOLVO, epic: '', value: 1 }), { type: 'Fund', sector: 'Not set', region: 'Not set' });
	// Where Yahoo says it trades wins over its currency.
	const found = { symbol: 'VIE.PA', name: '', type: 'Stock', sector: 'Utilities', region: 'Europe', dividend_pct: 0, month: '' };
	assert.equal(autoTags({ ...VOLVO, found }).region, 'Europe');
	assert.equal(autoTags({ ...VOLVO, found: { ...found, region: '' } }).region, 'Sweden');
	// A picked tag wins.
	const e = { accounts: [], holdings: [{ ...VOLVO, account: '', region: 'Global' }] } as unknown as Economy;
	assert.equal(pieces(e, PRICES)[0].region, 'Global');
});

test('monthly change takes the savings off and skips accounts not noted both months', () => {
	const e = {
		accounts: [{ name: 'ISK', kind: 'investment', balance: 0, monthly: 1000 }],
		history: [
			{ month: '2026-10', balances: { ISK: 100000 } },
			{ month: '2026-11', balances: { ISK: 103000, New: 50000 } },
			{ month: '2027-01', balances: { ISK: 103000, New: 55000 } }
		]
	} as unknown as Economy;
	const rows = monthlyChange(e, ['ISK', 'New']);
	assert.deepEqual(rows[0], { month: '2026-11', change: 2000, pct: 0.02 });
	// Two months' savings off ISK over the gap; New counts from when it was noted.
	assert.equal(rows[1].change, 0 - 2000 + 5000);
});

test('the dividend yield weighs each holding by its value, the rest of growing accounts paying none', () => {
	const found = { symbol: 'V', name: 'Volvo', type: 'Stock', sector: 'Industrials', region: 'Sweden', dividend_pct: 2, month: '2026-12' };
	const e = {
		accounts: [
			{ name: 'ISK', kind: 'investment', balance: 56000, rest: 28000 },
			{ name: 'Bank', kind: 'cash', balance: 100000 }
		],
		holdings: [{ ...VOLVO, account: 'ISK' }]
	} as unknown as Economy;
	assert.equal(dividendYield(e, PRICES, '2026-12-02'), null);
	e.holdings[0].found = found;
	// 28 000 of 56 000 in a 2% payer; the bank account doesn't grow, so it doesn't count.
	assert.equal(dividendYield(e, PRICES, '2026-12-02'), 1);
	assert.equal(pieces(e, PRICES, '2026-12-02')[0].sector, 'Industrials');
	// Asked again next month, or when the symbol is changed.
	assert.equal(toLookUp(e.holdings, '2026-12-20').length, 0);
	assert.equal(toLookUp(e.holdings, '2027-01-01').length, 1);
	assert.equal(toLookUp([{ ...e.holdings[0], yahoo: 'VOLV-B.ST' }], '2026-12-20').length, 1);
	// And once more when it was asked before Yahoo gave regions.
	assert.equal(toLookUp([{ ...e.holdings[0], found: { ...found, region: undefined } }], '2026-12-20').length, 1);
});

test('the overview leaves property out only when it is turned off', () => {
	const accounts = [
		{ name: 'Home', kind: 'property', balance: 3000000 },
		{ name: 'Mortgage', kind: 'loan', balance: 2000000 },
		{ name: 'Avanza', kind: 'investment', balance: 100000 }
	] as Account[];
	const e = { accounts } as Economy;
	assert.equal(netWorth(counted(e), '2026-12-03'), 1100000);
	e.include_property = false;
	assert.deepEqual(counted(e).map((a) => a.name), ['Mortgage', 'Avanza']);
	assert.equal(netWorth(counted(e), '2026-12-03'), -1900000);
});

test('a holding not on IG is priced from Yahoo, and its typed value is the fallback', () => {
	const wm: Holding = { ...BTC, name: 'Waste Management', epic: '', yahoo: 'WM', quantity: 3, gav: 200, value: 5000 };
	assert.equal(valueOf(wm, PRICES), 5000);
	const prices = { ...PRICES, 'yahoo:WM': { '2026-12-02': 220 } };
	assert.equal(valueOf(wm, prices), 3 * 220 * 11);
	assert.deepEqual(valueHistory([wm], prices), [{ day: '2026-12-02', value: 7260 }]);
	// An IG market wins over the Yahoo symbol.
	assert.equal(valueOf({ ...wm, epic: 'B', quantity: 1 }, prices), 990000);
});

test('buying more moves the GAV towards today\'s price', () => {
	const more = addShares(VOLVO, 100, PRICES);
	assert.equal(more.quantity, 200);
	assert.equal(more.gav, 265);
	// Without a GAV or a price yet, only the count changes.
	assert.equal(addShares({ ...VOLVO, gav: 0 }, 1, PRICES).gav, 0);
	assert.deepEqual(addShares({ ...VOLVO, epic: 'none' }, 1, PRICES), { ...VOLVO, epic: 'none', quantity: 101 });
});
