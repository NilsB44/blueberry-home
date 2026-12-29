/** The owner's economy page. The API only stores this; every sum and rule is worked out here. */

export type AccountKind = 'cash' | 'investment' | 'pension' | 'property' | 'loan' | 'other';
// monthly: saved into it on the 25th, or for a loan paid off on the 25th. since: the day balance was entered (YYYY-MM-DD).
// icon: an emoji, or a website (avanza.se) whose logo the Pi fetches and caches. Unset: the kind's emoji.
// What something is, where and in what, for the analysis tab. Unset: see tagsOf.
export type Tags = { type?: string; sector?: string; region?: string };
export const TYPES = ['Stock', 'Fund', 'ETF', 'Index', 'Crypto', 'Bonds', 'Lending', 'Cash', 'Pension', 'Property', 'Other'];
export const SECTORS = [
	'Technology',
	'Health care',
	'Financials',
	'Industrials',
	'Consumer discretionary',
	'Consumer staples',
	'Communication services',
	'Energy',
	'Materials',
	'Utilities',
	'Real estate',
	'Mixed'
];
export const REGIONS = ['Sweden', 'Nordics', 'Europe', 'North America', 'Asia', 'Emerging markets', 'Global'];
// rest: for an account that holdings count toward, the part of its balance they don't cover (cash,
// funds not on IG), so the balance follows their prices. Its tags describe that part. null: worked
// out from the balance once its holdings all have a price, so adding one never changes the balance.
export type Account = Tags & {
	name: string;
	kind: AccountKind;
	balance: number;
	monthly?: number;
	since?: string | null;
	icon?: string | null;
	rest?: number | null;
};
export type Subscription = { name: string; price: number; period: 'month' | 'year'; icon?: string | null };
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
// earned: what the earn apps have paid in all, in USD, for the costs page. log: every time
// both totals were typed in (day YYYY-MM-DD), oldest first, for the earn page's chart.
export type EarnedOn = { day: string; earnapp: number; honeygain: number };
export type Earned = { earnapp: number; honeygain: number; log: EarnedOn[] };
// net_worth: what the chosen accounts are worth, loans taken off; dividends: SEK a year from them;
// debt: what is owed on the chosen loans. investments: from before accounts could be chosen.
export type GoalKind = 'net_worth' | 'investments' | 'dividends' | 'debt';
// accounts: the names of the accounts it counts; empty for the kind's default (see pick).
// start: its value when it was set, to measure progress from (for debts and balances below zero).
// completed: the day it first reached its target (YYYY-MM-DD); it then shows under Completed.
export type Goal = { name: string; kind: GoalKind; target: number; accounts?: string[]; start?: number | null; completed?: string | null };
// The assumptions every goal is projected with, in % a year.
export type Growth = { return_pct: number; dividend_pct: number };
// One month's totals, noted when the page is opened, for each goal's history.
// balances: each account's value by name, loans as what is owed.
// pieces: what everything owned was in that month (see pieces), for the analysis over time;
// missing in months noted before it was kept.
export type Snapshot = { month: string; balances: Record<string, number>; pieces?: Omit<Piece, 'dividend'>[] };
// A share, index or coin priced daily from IG. epic: IG's id for its market. gav: the average
// price paid per share, in its currency (0: not known).
// fx_epic: IG's market for its currency in SEK, if not SEK. scale: IG's price times this is the price
// (0.01 for prices in cents). account: the account whose balance becomes the value of its holdings.
// What Yahoo Finance says a holding is, and the month it was asked (YYYY-MM), to ask again next month.
export type Found = { symbol: string; name: string; type: string; sector: string; region?: string; dividend_pct: number; currency?: string; month: string };
// yahoo: its Yahoo Finance symbol, found by name the first time; found: what Yahoo said. With no
// epic (not on IG), its daily price comes from Yahoo for that symbol.
// value: SEK, typed by hand, for one neither IG nor Yahoo can price (most funds); then epic is ''.
export type Holding = Tags & {
	name: string;
	value?: number;
	yahoo?: string;
	found?: Found | null;
	epic: string;
	quantity: number;
	gav: number;
	fx_epic: string;
	scale: number;
	account: string;
	// A push when the price moves alert_pct % within alert_days. 0: none.
	alert_pct: number;
	alert_days: number;
	// The names IG shows for the market and the currency market, as picked in the search.
	market_name?: string;
	fx_name?: string;
};
// Each market's price by day (YYYY-MM-DD), oldest first, as IG quoted it.
export type Prices = Record<string, Record<string, number>>;
export type Economy = {
	accounts: Account[];
	subscriptions: Subscription[];
	rules: Rules;
	wishlist: WishItem[];
	earned: Earned;
	goals: Goal[];
	growth: Growth;
	history: Snapshot[];
	// Birth year, to compare with others the same age. null: not set.
	born: number | null;
	holdings: Holding[];
	life: LifeGoal[];
	// The number in the owner's Goodreads profile link. null: not set.
	goodreads_id: string | null;
	// false: the overview leaves property accounts (the home's estimated value) out of its totals.
	include_property?: boolean;
};

export type LifeArea = 'learning' | 'health' | 'social' | 'reading' | 'other';
// done/target: a count, like books read of 20, unless it has steps. Dates are YYYY-MM-DD.
export type LifeGoal = {
	name: string;
	area: LifeArea;
	done: number;
	target: number;
	unit: string;
	steps: { name: string; done: boolean }[];
	added: string;
	deadline: string | null;
	// done is the books on the Goodreads read shelf that aren't in seen (the shelf when first counted).
	goodreads?: boolean;
	seen?: string[] | null;
	// The day it was first done; it then shows under Completed.
	completed?: string | null;
};

/** Counts a Goodreads goal from the read shelf's titles: the books added since it was set. */
export function countShelf(g: LifeGoal, titles: string[]) {
	g.seen ??= titles;
	const before = new Set(g.seen);
	g.done = titles.filter((t) => !before.has(t)).length;
}

/** The profile number from a Goodreads profile link (or the number itself), or null. */
export const goodreadsId = (link: string) => link.match(/(?:user\/show\/|^)(\d{1,12})/)?.[1] ?? null;

export const AREAS: { id: LifeArea; label: string; icon: string }[] = [
	{ id: 'learning', label: 'Learning', icon: '🗣️' },
	{ id: 'health', label: 'Health & gym', icon: '💪' },
	{ id: 'social', label: 'People', icon: '🤝' },
	{ id: 'reading', label: 'Reading', icon: '📚' },
	{ id: 'other', label: 'Other', icon: '⭐' }
];

/** How far along a life goal is, from 0 to 1: its steps done, or its count of the target. */
export const lifeProgress = (g: LifeGoal) =>
	g.steps.length
		? g.steps.filter((s) => s.done).length / g.steps.length
		: Math.min(1, Math.max(0, g.done / (g.target || 1)));

/** What is left per week to make the deadline, or null when there is none or it is done. Weeks
 * count from today to the deadline, at least one. */
export function pace(g: LifeGoal, today = isoDate()) {
	if (!g.deadline || lifeProgress(g) >= 1) return null;
	const left = g.steps.length ? g.steps.filter((s) => !s.done).length : g.target - g.done;
	const days = (new Date(g.deadline + 'T00:00:00').getTime() - new Date(today + 'T00:00:00').getTime()) / 86_400_000;
	return { perWeek: left / Math.max(1, days / 7), late: days < 0 };
}

// The website in an icon typed as avanza.se, https://www.avanza.se/ or Avanza.se; null for an emoji.
export function logoDomain(icon: string | null | undefined): string | null {
	const d = (icon ?? '').trim().toLowerCase().replace(/^https?:\/\//, '').split('/')[0];
	return /^([a-z0-9-]+\.)+[a-z]{2,24}$/.test(d) ? d : null;
}

// Offered when picking an icon: logos by website, then emoji. Anything else can be typed.
export const ICONS: { value: string; label: string }[] = [
	...Object.entries({
		Avanza: 'avanza.se',
		Nordnet: 'nordnet.se',
		Trine: 'trine.com',
		OKX: 'okx.com',
		Montrose: 'montrose.io',
		'Danske Bank': 'danskebank.se',
		CSN: 'csn.se',
		Enerfip: 'enerfip.eu',
		YouTube: 'youtube.com',
		Claude: 'claude.ai',
		'World of Warcraft': 'worldofwarcraft.blizzard.com'
	}).map(([label, value]) => ({ value, label })),
	...['🏦', '📈', '🏠', '🎓', '💳', '💵', '🪙', '🏖️', '📱', '🛡️', '🎮', '📺', '🤖', '⭐'].map((value) => ({ value, label: value }))
];

export const KIND_ICON: Record<AccountKind, string> = { cash: '💵', investment: '📈', pension: '🏖️', property: '🏠', loan: '💳', other: '⭐' };

export const KINDS: { id: AccountKind; label: string }[] = [
	{ id: 'cash', label: 'Cash & savings' },
	{ id: 'investment', label: 'Investments' },
	{ id: 'pension', label: 'Pension' },
	{ id: 'property', label: 'Property' },
	{ id: 'other', label: 'Other' },
	{ id: 'loan', label: 'Loans' }
];

// The kinds the yearly return grows, and that pay dividends. The rest only grow by their monthly saving.
const GROWS: AccountKind[] = ['investment', 'pension'];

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

const signed = (a: Account, today: string) => (a.kind === 'loan' ? -current(a, today) : current(a, today));

export const netWorth = (accounts: Account[], today = isoDate()) => accounts.reduce((s, a) => s + signed(a, today), 0);

/** The accounts the overview counts: property left out when the owner turned it off. */
export const counted = (e: Economy) => (e.include_property === false ? e.accounts.filter((a) => a.kind !== 'property') : e.accounts);

export const totalOf = (accounts: Account[], kind: AccountKind, today = isoDate()) =>
	accounts.filter((a) => a.kind === kind).reduce((s, a) => s + current(a, today), 0);

/** Note this month's balances in the history, replacing an earlier note from the same month, and
 * with prices what everything owned is in. Returns whether anything changed. Keeps 50 years. */
export function record(e: Economy, today = isoDate(), prices?: Prices) {
	if (!e.accounts.length) return false;
	const balances: Record<string, number> = {};
	for (const a of e.accounts) balances[a.name] = (balances[a.name] ?? 0) + Math.round(current(a, today));
	const s: Snapshot = { month: today.slice(0, 7), balances };
	const last = e.history.at(-1);
	if (prices) s.pieces = pieces(e, prices, today).map(({ dividend, ...p }) => ({ ...p, value: Math.round(p.value) }));
	else if (last?.month === s.month && last.pieces) s.pieces = last.pieces;
	if (last && JSON.stringify(last) === JSON.stringify(s)) return false;
	if (last?.month === s.month) e.history[e.history.length - 1] = s;
	else e.history.push(s);
	if (e.history.length > 600) e.history.shift();
	return true;
}

/** A goal's value in each noted month, counting the accounts it counts today. */
export function historyOf(goal: Goal, e: Economy) {
	const chosen = pick(goal, e.accounts);
	return e.history.map((h) => {
		const sum = (f: (a: Account) => boolean) =>
			[...new Set(chosen.filter(f).map((a) => a.name))].reduce((s, n) => s + (h.balances[n] ?? 0), 0);
		const owned = sum((a) => a.kind !== 'loan');
		const owed = sum((a) => a.kind === 'loan');
		const value = {
			net_worth: owned - owed,
			investments: owned - owed,
			dividends: (sum((a) => GROWS.includes(a.kind)) * e.growth.dividend_pct) / 100,
			debt: owed
		}[goal.kind];
		return { month: h.month, value };
	});
}

/** What Avanza's customers held there, by age, in SEK (Avanza, October 2021, via RikaTillsammans).
 * Not total net worth: Sweden has no wealth statistics by age since 2007. */
export const AVANZA_BY_AGE: { age: number; median: number; mean: number }[] = [
	{ age: 30, median: 38_820, mean: 161_176 },
	{ age: 35, median: 56_031, mean: 252_739 },
	{ age: 40, median: 77_192, mean: 382_972 },
	{ age: 45, median: 84_462, mean: 460_029 },
	{ age: 50, median: 76_337, mean: 547_542 },
	{ age: 55, median: 80_013, mean: 614_295 },
	{ age: 60, median: 100_252, mean: 766_863 },
	{ age: 65, median: 120_020, mean: 789_538 }
];

export const monthly = (s: Subscription) => (s.period === 'month' ? s.price : s.price / 12);

export const subscriptionsPerMonth = (subs: Subscription[]) => subs.reduce((s, x) => s + monthly(x), 0);

export const GOAL_KINDS: { id: GoalKind; label: string }[] = [
	{ id: 'net_worth', label: 'Balance' },
	{ id: 'dividends', label: 'Dividends/year' },
	{ id: 'debt', label: 'Loans owed' }
];

/** A goal's name, or else what kind it is. */
export const label = (g: Goal) => g.name || (GOAL_KINDS.find((k) => k.id === g.kind)?.label ?? 'Investments');

/** The accounts a goal counts: the ones it names, or else all of them (all loans, for a debt goal;
 * investments, for a goal from before accounts could be chosen). */
export function pick(goal: Goal, accounts: Account[]) {
	if (goal.accounts?.length) return accounts.filter((a) => goal.accounts!.includes(a.name));
	if (goal.kind === 'debt') return accounts.filter((a) => a.kind === 'loan');
	if (goal.kind === 'investments') return accounts.filter((a) => a.kind === 'investment');
	return accounts;
}

/** A goal's value month by month from today, for up to `years`, and the first month it reaches
 * the target (0: already there; null: not within `years`). Savings, payoffs and growth are monthly.
 * A debt goal is reached when what is owed falls to the target or below. */
export function project(goal: Goal, all: Account[], g: Growth, today = isoDate(), years = 50) {
	const accounts = pick(goal, all);
	const sum = (f: (a: Account) => number, grows: boolean) =>
		accounts.filter((a) => a.kind !== 'loan' && GROWS.includes(a.kind) === grows).reduce((s, a) => s + f(a), 0);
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
		investments: () => grow + flat - owed(),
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

/** How far along a goal is, from 0 to 1. Savings count from zero; a debt goal, or a balance that
 * starts below zero (like a loan alone), counts from its value when the goal was set. */
export function progress(goal: Goal, now: number) {
	const clamp = (x: number) => Math.min(1, Math.max(0, x));
	const start = goal.start ?? now;
	if (goal.kind === 'debt') {
		if (now <= goal.target) return 1;
		return start > goal.target ? clamp((start - now) / (start - goal.target)) : 0;
	}
	if (now >= goal.target) return 1;
	if (goal.target > 0 && now >= 0) return clamp(now / goal.target);
	return start < goal.target ? clamp((now - start) / (goal.target - start)) : 0;
}

/** The month `months` after today's, as "March 2029". */
export const monthName = (months: number, today = new Date(), month: 'long' | 'short' = 'long') =>
	new Date(today.getFullYear(), today.getMonth() + months, 1).toLocaleDateString('en-GB', {
		month,
		year: 'numeric'
	});

/** Order by when expected: reached first, then soonest, never last. */
export const soonest = (a: number | null, b: number | null) =>
	a === b ? 0 : a === null ? 1 : b === null ? -1 : a - b;

/** Order goals easiest first: most done first, then soonest expected. */
export const easiest = (a: { done: number; reached: number | null }, b: { done: number; reached: number | null }) =>
	b.done - a.done || soonest(a.reached, b.reached);

const compact = new Intl.NumberFormat('en', { notation: 'compact', maximumFractionDigits: 1 });
/** A short amount for chart labels: "100K kr", "1.2M kr". */
export const short = (n: number) => `${compact.format(Math.round(n))} kr`;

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

/** A market's price on a day, or the last one before it; null when there is none yet. */
export function priceOn(prices: Prices, epic: string, day?: string) {
	const series = prices[epic] ?? {};
	let found: number | null = null;
	for (const d of Object.keys(series).sort()) if (!day || d <= day) found = series[d];
	return found;
}

/** Where a holding's daily price is kept: its IG market, else its Yahoo symbol, as the hub stores it. */
export const priceKey = (h: Holding) => h.epic || (h.yahoo ? `yahoo:${h.yahoo}` : '');

/** A holding's value in SEK on a day (the latest without one), or null while a price is missing.
 * One not on IG without a Yahoo price falls back on its value typed by hand. */
export function valueOf(h: Holding, prices: Prices, day?: string) {
	const price = priceKey(h) ? priceOn(prices, priceKey(h), day) : null;
	if (price === null && !h.epic) return h.value && h.value > 0 ? h.value : null;
	const fx = h.fx_epic ? priceOn(prices, h.fx_epic, day) : 1;
	return price === null || fx === null ? null : h.quantity * price * h.scale * fx;
}

/** A holding after buying more at today's price, like a monthly saving: its GAV becomes the
 * average of what it was and today's price, when both are known. */
export function addShares(h: Holding, more: number, prices: Prices): Holding {
	const price = priceKey(h) ? priceOn(prices, priceKey(h)) : null;
	const quantity = h.quantity + more;
	const gav = h.gav > 0 && price !== null ? (h.quantity * h.gav + more * price * h.scale) / quantity : h.gav;
	return { ...h, quantity, gav: Math.round(gav * 10000) / 10000 };
}

/** What was paid for a holding in SEK: its GAV, converted at today's rate. null when its GAV or
 * that rate isn't known, so no gain is shown. */
export function costOf(h: Holding, prices: Prices) {
	const fx = h.fx_epic ? priceOn(prices, h.fx_epic) : 1;
	return h.gav > 0 && fx !== null ? h.quantity * h.gav * fx : null;
}

// IG's market for each currency's price in SEK; SEK needs none.
export const CURRENCIES: Record<string, string> = { SEK: '', EUR: 'CS.D.EURSEK.CFD.IP', USD: 'CS.D.USDSEK.CFD.IP' };

/** The currency a holding is priced in, like EUR; 'other' for one found by search. */
export const currencyOf = (h: Holding) => Object.keys(CURRENCIES).find((c) => CURRENCIES[c] === h.fx_epic) ?? 'other';

/** What a holding still needs before it can be saved, in plain words. Empty when it is ready. */
export function missing(h: Holding): string[] {
	const out: string[] = [];
	if (!h.name?.trim()) out.push('A name, like Cencora.');
	if (!(h.quantity > 0)) out.push('How many you own, more than 0.');
	if (h.gav != null && !(h.gav >= 0)) out.push('A GAV of 0 or more (0: not known).');
	if (!(h.scale > 0)) out.push('A scale above 0 (normally 1).');
	if (h.alert_pct != null && !(h.alert_pct >= 0)) out.push('An alert % of 0 or more (0: no alert).');
	if (!(Number.isInteger(h.alert_days) && h.alert_days >= 1 && h.alert_days <= 365)) out.push('Alert days from 1 to 365.');
	return out;
}

/** The holdings, with their place in the list, grouped by the account they count toward. */
export function byAccount(holdings: Holding[]) {
	const groups = new Map<string, { h: Holding; i: number }[]>();
	holdings.forEach((h, i) => groups.set(h.account, [...(groups.get(h.account) ?? []), { h, i }]));
	return [...groups].sort(([a], [b]) => (!a ? 1 : !b ? -1 : a.localeCompare(b)));
}

export const SORTS = { value: 'Value', gain: 'Gain', gain_pct: 'Gain %', dividend: 'Dividend %', name: 'Name' } as const;
export type Sort = keyof typeof SORTS;

/** Holdings in the order picked: the biggest first, by name A to Z; those with nothing to sort by
 * (no price, no GAV) last. value and cost: each holding's in SEK by its place in the list. */
export function sortHoldings<T extends { h: Holding; i: number }>(list: T[], by: Sort, value: (number | null)[], cost: (number | null)[]) {
	const key = ({ h, i }: T): number | null => {
		const v = value[i], c = cost[i];
		if (by === 'value') return v;
		if (by === 'dividend') return h.found?.dividend_pct ?? null;
		if (v === null || c === null) return null;
		return by === 'gain' ? v - c : c > 0 ? (v - c) / c : null;
	};
	if (by === 'name') return [...list].sort((a, b) => a.h.name.localeCompare(b.h.name));
	return [...list].sort((a, b) => {
		const x = key(a), y = key(b);
		return x === null ? (y === null ? 0 : 1) : y === null ? -1 : y - x;
	});
}

/** All holdings' value in SEK, on each day that has prices for every one of them. */
export function valueHistory(holdings: Holding[], prices: Prices) {
	const days = [...new Set(holdings.flatMap((h) => Object.keys(prices[priceKey(h)] ?? {})))].sort();
	const out: { day: string; value: number }[] = [];
	for (const day of days) {
		const values = holdings.map((h) => valueOf(h, prices, day));
		if (values.every((v) => v !== null)) out.push({ day, value: values.reduce((s: number, v) => s + v!, 0) });
	}
	return out;
}

/** What the holdings counting toward an account are worth today; null when there are none or one
 * has no price yet. */
export function heldValue(e: Economy, account: string, prices: Prices) {
	const values = e.holdings.filter((h) => h.account && h.account === account).map((h) => valueOf(h, prices));
	return !values.length || values.some((v) => v === null) ? null : values.reduce((s: number, v) => s + v!, 0);
}

/** Sets each account that holdings name to their value today plus its rest; a rest not yet worked
 * out becomes what the balance has beyond them, keeping the balance. Monthly savings since the last
 * sync go into the rest, as they are not in the holdings yet. Returns whether anything changed. */
export function syncAccounts(e: Economy, prices: Prices, today = isoDate()) {
	let changed = false;
	for (const a of e.accounts) {
		const held = heldValue(e, a.name, prices);
		if (held === null) continue;
		const saved = projected(a, today);
		if (a.rest === null) (a.rest = Math.round(current(a, today) - held)), (changed = true);
		else if (saved) (a.rest = (a.rest ?? 0) + saved), (changed = true);
		const sum = Math.round(held + (a.rest ?? 0));
		if (sum !== a.balance || a.since !== today) (a.balance = sum), (a.since = today), (changed = true);
	}
	return changed;
}

const KIND_TYPE: Record<AccountKind, string> = { cash: 'Cash', investment: 'Other', pension: 'Pension', property: 'Property', loan: 'Other', other: 'Other' };
// The region a share most likely trades in, from the currency it is priced in.
const FX_REGION: [RegExp, string][] = [
	[/USD|CAD/, 'North America'],
	[/NOK|DKK/, 'Nordics'],
	[/EUR|GBP|CHF/, 'Europe'],
	[/JPY|HKD|CNH|CNY|SGD/, 'Asia']
];

/** The tags a holding shows when none are picked: a share on IG is a stock, one valued by hand a
 * fund; its region is where Yahoo says it trades, else one priced in SEK is Swedish, in USD North
 * American, and so on. */
export function autoTags(h: Holding): Required<Tags> {
	const fx = `${h.fx_epic} ${h.fx_name ?? ''}`.toUpperCase();
	const region = !h.epic ? 'Not set' : !h.fx_epic ? 'Sweden' : (FX_REGION.find(([re]) => re.test(fx))?.[1] ?? 'Not set');
	return { type: h.found?.type || (h.epic ? 'Stock' : 'Fund'), sector: h.found?.sector || 'Not set', region: h.found?.region || region };
}

/** The holdings to ask Yahoo Finance about this month: never asked, asked in an earlier month or
 * before it gave regions, or whose symbol was changed since. */
export const toLookUp = (holdings: Holding[], today = isoDate()) =>
	holdings.filter((h) => !h.found || h.found.month !== today.slice(0, 7) || h.found.region === undefined || (h.yahoo && h.yahoo !== h.found.symbol));

/** The dividend yield, in %, of the accounts that grow (investments and pensions), from what Yahoo
 * says each holding in them pays: 50% in a 2% payer and the rest in nothing is 1%. null until a
 * holding has been looked up, so the yield typed on the goals page stays. */
export function dividendYield(e: Economy, prices: Prices, today = isoDate()) {
	if (!e.holdings.some((h) => h.found)) return null;
	const grows = new Set(e.accounts.filter((a) => GROWS.includes(a.kind)).map((a) => a.name));
	const list = pieces(e, prices, today).filter((p) => grows.has(p.account));
	const total = list.reduce((s, p) => s + p.value, 0);
	return total > 0 ? Math.round((list.reduce((s, p) => s + p.value * p.dividend, 0) / total) * 100) / 100 : null;
}
// dividend: % a year it pays, from Yahoo; 0 for an account's rest.
export type Piece = { name: string; account: string; value: number; type: string; sector: string; region: string; dividend: number };

/** Everything owned, in SEK today, as holdings and each account's part they don't cover, with
 * their tags. Loans are left out: this is what the money is in, not what is owed. */
const tag = (t: Tags, auto: Tags) => ({ type: t.type || auto.type!, sector: t.sector || auto.sector || 'Not set', region: t.region || auto.region || 'Not set' });

export function pieces(e: Economy, prices: Prices, today = isoDate()): Piece[] {
	const out: Piece[] = [];
	for (const h of e.holdings) {
		const value = valueOf(h, prices);
		const name = e.accounts.some((a) => a.name === h.account && a.kind !== 'loan') ? h.account : 'No account';
		if (value) out.push({ name: h.name, account: name, value, ...tag(h, autoTags(h)), dividend: h.found?.dividend_pct ?? 0 });
	}
	for (const a of e.accounts.filter((a) => a.kind !== 'loan')) {
		const held = out.filter((p) => p.account === a.name).reduce((s, p) => s + p.value, 0);
		const value = current(a, today) - held;
		if (value >= 1) out.push({ name: held ? `${a.name}: the rest` : a.name, account: a.name, value, ...tag(a, { type: KIND_TYPE[a.kind] }), dividend: 0 });
	}
	return out;
}

/** What everything owned was in, in a noted month: as noted, or for a month noted before that was
 * kept, each account's balance as one piece with the account's tags. */
export function monthPieces(e: Economy, s: Snapshot): Piece[] {
	if (s.pieces) return s.pieces.map((p) => ({ ...p, dividend: 0 }));
	return Object.entries(s.balances).flatMap(([name, value]) => {
		const a = e.accounts.find((a) => a.name === name);
		if (a?.kind === 'loan' || !(value >= 1)) return [];
		return [{ name, account: name, value, ...tag(a ?? {}, { type: a ? KIND_TYPE[a.kind] : 'Other' }), dividend: 0 }];
	});
}

/** Each noted month's share of each label, split by one field of the pieces kept: what isn't one
 * of the labels counts as Other when Other is one of them. null for a month with nothing kept. */
export function shareHistory(e: Economy, keep: (p: Piece) => boolean, by: 'account' | 'type' | 'sector' | 'region' | 'name', labels: string[]) {
	return e.history.map((s) => {
		const list = monthPieces(e, s).filter(keep);
		const total = list.reduce((sum, p) => sum + p.value, 0);
		const shares: Record<string, number | null> = Object.fromEntries(labels.map((l) => [l, total > 0 ? 0 : null]));
		for (const p of total > 0 ? list : []) {
			const label = labels.includes(p[by]) ? p[by] : 'Other';
			if (label in shares) shares[label]! += p.value / total;
		}
		return { month: s.month, shares };
	});
}

export type Slice = { label: string; value: number; share: number; items: Piece[] };

/** The pieces summed by one of their fields, largest first, with each one's share of them all.
 * Past max slices the smallest are folded into Other, so the colours stay few enough to tell apart. */
export function slices(list: Piece[], by: 'account' | 'type' | 'sector' | 'region' | 'name', max = 8): Slice[] {
	const total = list.reduce((s, p) => s + p.value, 0) || 1;
	const groups = new Map<string, Piece[]>();
	for (const p of list) groups.set(p[by], [...(groups.get(p[by]) ?? []), p]);
	const all = [...groups].map(([label, items]) => {
		const value = items.reduce((s, p) => s + p.value, 0);
		return { label, value, share: value / total, items: items.sort((a, b) => b.value - a.value) };
	});
	all.sort((a, b) => b.value - a.value);
	if (all.length <= max) return all;
	const rest = all.slice(max - 1).flatMap((x) => x.items);
	const value = rest.reduce((s, p) => s + p.value, 0);
	return [...all.slice(0, max - 1), { label: 'Other', value, share: value / total, items: rest }];
}

const monthsBetween = (a: string, b: string) => (+b.slice(0, 4) - +a.slice(0, 4)) * 12 + (+b.slice(5, 7) - +a.slice(5, 7));

/** How much the named accounts grew from each noted month to the next, their monthly savings
 * taken off, so it is what they earned rather than what was put in. Only accounts noted in both
 * months count, so a new account isn't a gain. pct is of the month before. */
export function monthlyChange(e: Economy, names: string[]) {
	const out: { month: string; change: number; pct: number }[] = [];
	for (let i = 1; i < e.history.length; i++) {
		const [a, b] = [e.history[i - 1], e.history[i]];
		const both = names.filter((n) => n in a.balances && n in b.balances);
		const saved = e.accounts.filter((x) => both.includes(x.name)).reduce((s, x) => s + (x.monthly ?? 0), 0);
		const prev = both.reduce((s, n) => s + a.balances[n], 0);
		const change = both.reduce((s, n) => s + b.balances[n], 0) - prev - saved * monthsBetween(a.month, b.month);
		if (prev > 0) out.push({ month: b.month, change, pct: change / prev });
	}
	return out;
}

/** A line through points spread over 300 wide and 100 high, fitted to their own range so small
 * changes show, negative values too. */
export function trend(points: number[]) {
	const lo = Math.min(...points);
	const span = Math.max(...points) - lo || 1;
	return points.map((v, i) => `${(i / Math.max(1, points.length - 1)) * 300},${95 - ((v - lo) / span) * 90}`).join(' ');
}

/** A line through points spread over 300 wide and 100 high, the target's height, and the scale. */
export function chart(points: number[], target: number, months: number) {
	const top = Math.max(target, ...points) * 1.05 || 1;
	const bottom = Math.min(0, ...points);
	const y = (v: number) => 100 - ((v - bottom) / (top - bottom)) * 100;
	return { line: points.map((v, i) => `${(i / months) * 300},${y(v)}`).join(' '), target: y(target), top, bottom };
}

// An extra monthly amount invested, for What if, in an account of its own.
const EXTRA = '(extra)';
export const withExtra = (e: Economy, extra: number) =>
	extra ? [...e.accounts, { name: EXTRA, kind: 'investment' as const, balance: 0, monthly: extra }] : e.accounts;

/** A goal's projection, charted a bit past the month it is reached, or 30 years when it isn't.
 * The extra counts towards a goal that names its accounts too. */
export function plan(goal: Goal, e: Economy, growth = e.growth, extra = 0) {
	const counted = extra && goal.accounts?.length ? { ...goal, accounts: [...goal.accounts, EXTRA] } : goal;
	const { points, reached } = project(counted, withExtra(e, extra), growth);
	const months = reached === null ? 360 : Math.min(600, Math.max(12, Math.ceil(reached * 1.25)));
	const c = chart(points.slice(0, months + 1), goal.target, months);
	return { ...c, now: points[0], reached, months, dot: reached && (reached / months) * 300 };
}

export const unit = (g: Goal) => (g.kind === 'dividends' ? ' a year' : '');

/** Marks the goals that have just reached 100% as completed today, so they move to Completed. */
export function complete(e: Economy, today = isoDate()) {
	for (const g of e.goals)
		if (!g.completed && progress(g, project(g, e.accounts, e.growth, today).points[0]) >= 1) g.completed = today;
	for (const g of e.life) if (!g.completed && lifeProgress(g) >= 1) g.completed = today;
}
