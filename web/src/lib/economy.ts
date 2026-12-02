/** The owner's economy page. The API only stores this; every sum and rule is worked out here. */

export type AccountKind = 'cash' | 'investment' | 'pension' | 'property' | 'loan' | 'other';
// monthly: saved into it on the 25th, or for a loan paid off on the 25th. since: the day balance was entered (YYYY-MM-DD).
export type Account = { name: string; kind: AccountKind; balance: number; monthly?: number; since?: string | null };
export type Subscription = { name: string; price: number; period: 'month' | 'year' };
export type Rules = {
	wait_days: number;
	big_price: number;
	big_wait_days: number;
	max_net_worth_pct: number;
	monthly_expenses: number;
	emergency_months: number;
	hourly_pay: number;
	max_work_hours: number;
	max_cost_per_use: number;
};
export type WishItem = { name: string; price: number; added: string; uses: number; checks: Record<string, boolean> };
// earned: what the earn apps have paid in all, in USD, for the costs page.
export type Earned = { earnapp: number; honeygain: number };
// net_worth and investments are balances; dividends is SEK a year; debt is what is owed on all loans.
export type GoalKind = 'net_worth' | 'investments' | 'dividends' | 'debt';
// start: what was owed when a debt goal was set, to measure progress from.
export type Goal = { name: string; kind: GoalKind; target: number; start?: number | null };
// The assumptions every goal is projected with, in % a year.
export type Growth = { return_pct: number; dividend_pct: number };
export type Economy = {
	accounts: Account[];
	subscriptions: Subscription[];
	rules: Rules;
	wishlist: WishItem[];
	earned: Earned;
	goals: Goal[];
	growth: Growth;
};

export const KINDS: { id: AccountKind; label: string }[] = [
	{ id: 'cash', label: 'Cash & savings' },
	{ id: 'investment', label: 'Investments' },
	{ id: 'pension', label: 'Pension' },
	{ id: 'property', label: 'Property' },
	{ id: 'other', label: 'Other' },
	{ id: 'loan', label: 'Loans' }
];

/** Today, or another day, as YYYY-MM-DD in local time. */
export const isoDate = (d = new Date()) =>
	`${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;

// The month of the latest 25th on or before a day, counted from year 0.
const lastPayday = (day: string) => {
	const [y, m, d] = day.split('-').map(Number);
	return y * 12 + m - (d >= 25 ? 0 : 1);
};

/** How many 25ths fell after since, up to and including today. A balance entered on the 25th
 * already holds that day's saving. */
export const paydays = (since: string, today: string) => Math.max(0, lastPayday(today) - lastPayday(since));

/** The part of a balance that is monthly savings added since it was last entered. For a loan it is
 * what was paid off, as a negative number, and never more than was owed. */
export function projected(a: Account, today = isoDate()) {
	const added = !a.monthly || !a.since ? 0 : a.monthly * paydays(a.since, today);
	return a.kind === 'loan' ? -Math.min(a.balance, added) : added;
}

export const current = (a: Account, today = isoDate()) => a.balance + projected(a, today);

/** Fold the savings so far into the balance, as of today: for a new balance or a new monthly amount. */
export function rebase(a: Account, today = isoDate()) {
	a.balance = current(a, today);
	a.since = today;
}

const signed = (a: Account) => (a.kind === 'loan' ? -current(a) : current(a));

export const netWorth = (accounts: Account[]) => accounts.reduce((s, a) => s + signed(a), 0);

export const totalOf = (accounts: Account[], kind: AccountKind) =>
	accounts.filter((a) => a.kind === kind).reduce((s, a) => s + current(a), 0);

export const monthly = (s: Subscription) => (s.period === 'month' ? s.price : s.price / 12);

export const subscriptionsPerMonth = (subs: Subscription[]) => subs.reduce((s, x) => s + monthly(x), 0);

export const GOAL_KINDS: { id: GoalKind; label: string }[] = [
	{ id: 'net_worth', label: 'Net worth' },
	{ id: 'investments', label: 'Investments only' },
	{ id: 'dividends', label: 'Dividends/year' },
	{ id: 'debt', label: 'Loans owed' }
];

// The kinds the yearly return grows. The rest only grow by their monthly saving.
const GROWS: AccountKind[] = ['investment', 'pension'];

/** A goal's value month by month from today, for up to `years`, and the first month it reaches
 * the target (0: already there; null: not within `years`). Savings, payoffs and growth are monthly.
 * A debt goal is reached when what is owed falls to the target or below. */
export function project(goal: Goal, accounts: Account[], g: Growth, today = isoDate(), years = 50) {
	const growing = goal.kind === 'net_worth' ? GROWS : ['investment'];
	const sum = (f: (a: Account) => number, grows: boolean) =>
		accounts.filter((a) => a.kind !== 'loan' && growing.includes(a.kind) === grows).reduce((s, a) => s + f(a), 0);
	const save = (a: Account) => a.monthly ?? 0;
	let grow = sum((a) => current(a, today), true);
	let flat = sum((a) => current(a, today), false);
	const growSave = sum(save, true);
	const flatSave = sum(save, false);
	const loans = accounts.filter((a) => a.kind === 'loan').map((a) => ({ owed: current(a, today), pay: save(a) }));
	const owed = () => loans.reduce((s, l) => s + l.owed, 0);
	const rate = (1 + g.return_pct / 100) ** (1 / 12) - 1;
	const value = {
		net_worth: () => grow + flat - owed(),
		investments: () => grow,
		dividends: () => (grow * g.dividend_pct) / 100,
		debt: owed
	}[goal.kind];
	const done = (v: number) => (goal.kind === 'debt' ? v <= goal.target : v >= goal.target);
	const points = [value()];
	let reached: number | null = done(points[0]) ? 0 : null;
	for (let m = 1; m <= years * 12; m++) {
		grow = grow * (1 + rate) + growSave;
		flat += flatSave;
		for (const l of loans) l.owed = Math.max(0, l.owed - l.pay);
		points.push(value());
		if (reached === null && done(points[m])) reached = m;
	}
	return { points, reached };
}

/** How far along a goal is, from 0 to 1. A debt goal counts from what was owed when it was set. */
export function progress(goal: Goal, now: number) {
	if (goal.kind !== 'debt') return goal.target > 0 ? Math.min(1, Math.max(0, now / goal.target)) : 1;
	if (now <= goal.target) return 1;
	const start = goal.start ?? now;
	return start > goal.target ? Math.min(1, Math.max(0, (start - now) / (start - goal.target))) : 0;
}

/** The month `months` after today's, as "March 2029". */
export const monthName = (months: number, today = new Date()) =>
	new Date(today.getFullYear(), today.getMonth() + months, 1).toLocaleDateString('en-GB', {
		month: 'long',
		year: 'numeric'
	});

/** "2 years 4 months", "5 months", "now". */
export function span(months: number) {
	const y = Math.floor(months / 12);
	const m = months % 12;
	const part = (n: number, w: string) => (n ? `${n} ${w}${n === 1 ? '' : 's'}` : '');
	return [part(y, 'year'), part(m, 'month')].filter(Boolean).join(' ') || 'now';
}

/** Yes/no questions to answer honestly before buying; a "yes" passes. */
export const QUESTIONS: { id: string; text: string }[] = [
	{ id: 'need', text: 'It replaces something broken or fills a real need, not just a want' },
	{ id: 'none_owned', text: "I don't already own something that does the job" },
	{ id: 'compared', text: 'I compared prices and looked for used or refurbished' },
	{ id: 'cash', text: 'I can pay in full now, with no credit or instalments' },
	{ id: 'full_price', text: 'I would still want it at full price, not only because it is on sale' },
	{ id: 'year', text: 'I will still use it a year from now' },
	{ id: 'space', text: 'I have a place for it (or something leaves when it arrives)' }
];

// question: the id of a yes/no question, answered by ticking it.
export type Verdict = { label: string; pass: boolean | null; detail: string; question?: string };

const DAY = 86_400_000;

export function daysSince(added: string, today = new Date()) {
	return Math.floor((today.getTime() - new Date(added + 'T00:00:00').getTime()) / DAY);
}

/** Every rule for one wishlist item. pass is null when a rule can't be judged yet (a setting is 0). */
export function judge(item: WishItem, e: Economy, today = new Date()): Verdict[] {
	const r = e.rules;
	const nw = netWorth(e.accounts);
	const cash = totalOf(e.accounts, 'cash');
	const big = item.price >= r.big_price;
	const wait = big ? r.big_wait_days : r.wait_days;
	const waited = daysSince(item.added, today);
	const out: Verdict[] = [
		{
			label: `${wait}-day rule${big ? ' (big purchase)' : ''}`,
			pass: waited >= wait,
			detail: waited >= wait ? `Waited ${waited} days` : `${wait - waited} more days to wait`
		},
		{
			label: `At most ${r.max_net_worth_pct}% of net worth`,
			pass: nw > 0 && item.price <= (nw * r.max_net_worth_pct) / 100,
			detail: nw > 0 ? `${pct(item.price, nw)} of ${sek(nw)}` : 'Net worth is not above zero'
		},
		r.monthly_expenses > 0
			? {
					label: `Leaves a ${r.emergency_months}-month buffer`,
					pass: cash - item.price >= r.emergency_months * r.monthly_expenses,
					detail: `${sek(cash - item.price)} cash left, buffer is ${sek(r.emergency_months * r.monthly_expenses)}`
				}
			: { label: 'Leaves an emergency buffer', pass: null, detail: 'Set your monthly expenses under Rules' },
		r.hourly_pay > 0
			? {
					label: `At most ${r.max_work_hours} hours of work`,
					pass: item.price / r.hourly_pay <= r.max_work_hours,
					detail: `${round(item.price / r.hourly_pay)} hours at ${sek(r.hourly_pay)}/h`
				}
			: { label: 'Hours of work', pass: null, detail: 'Set your hourly pay under Rules' },
		item.uses > 0
			? {
					label: `At most ${sek(r.max_cost_per_use)} per use`,
					pass: item.price / item.uses <= r.max_cost_per_use,
					detail: `${sek(item.price / item.uses)} over ${item.uses} uses`
				}
			: { label: 'Cost per use', pass: null, detail: 'Estimate how many times you will use it' }
	];
	for (const q of QUESTIONS) out.push({ label: q.text, pass: item.checks[q.id] ?? false, detail: '', question: q.id });
	return out;
}

const round = (n: number) => Math.round(n * 10) / 10;
const pct = (part: number, whole: number) => `${round((part / whole) * 100)}%`;

const fmt = new Intl.NumberFormat('sv-SE', { style: 'currency', currency: 'SEK', maximumFractionDigits: 0 });
export const sek = (n: number) => fmt.format(n);
