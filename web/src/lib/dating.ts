/** The owner's dating stats: daily counts per app (imported from Tinder and Hinge data exports
 * or typed in), real-life dates, and profile versions to compare photo sets by.
 *
 * Exports are read here in the browser and only daily counts are kept: the matches' messages,
 * names and photos in an export never leave the phone or laptop. */

export const APPS = ['tinder', 'hinge', 'bumble', 'other'] as const;
export type App = (typeof APPS)[number];
export const APP_NAME: Record<App, string> = { tinder: 'Tinder', hinge: 'Hinge', bumble: 'Bumble', other: 'Other' };

// convos: matches you started talking with, counted on the day of your first message.
export const COUNTS = ['opens', 'likes', 'passes', 'superlikes', 'matches', 'convos', 'sent', 'received'] as const;
export type Count = (typeof COUNTS)[number];
export const COUNT_NAME: Record<Count, string> = {
	opens: 'App opens',
	likes: 'Likes',
	passes: 'Passes',
	superlikes: 'Super likes',
	matches: 'Matches',
	convos: 'Conversations',
	sent: 'Messages sent',
	received: 'Messages received'
};
export type Counts = Partial<Record<Count, number>>;

/** One app's counts on one day. An import replaces the days it covers; typed-in ones add up. */
export type Day = Counts & { app: App; day: string; manual?: boolean };

export type DateEntry = {
	day: string;
	app: App;
	// A nickname or initials, to tell second dates apart.
	who: string;
	// 1 for a first date, 2 for a second, and so on.
	nth: number;
	rating: number | null;
	cost: number;
	notes: string;
};

/** What a profile looked like from a day on, until the next version for the same app. */
export type Profile = { app: App; since: string; photos: string[]; bio: string; notes: string };

export type Import = { app: App; at: string; from: string; to: string; days: number };

export type Dating = { days: Day[]; dates: DateEntry[]; profiles: Profile[]; imports: Import[] };

export const empty = (): Dating => ({ days: [], dates: [], profiles: [], imports: [] });

const isDay = (s: unknown): s is string => typeof s === 'string' && /^\d{4}-\d{2}-\d{2}/.test(s);

function bump(days: Map<string, Counts>, day: string, count: Count, n = 1) {
	const c = days.get(day) ?? {};
	c[count] = (c[count] ?? 0) + n;
	days.set(day, c);
}

const TINDER_USAGE: Record<string, Count> = {
	app_opens: 'opens',
	swipes_likes: 'likes',
	swipes_passes: 'passes',
	superlikes: 'superlikes',
	matches: 'matches',
	messages_sent: 'sent',
	messages_received: 'received'
};

/** Daily counts from Tinder's data.json (its Usage section, plus the day you first wrote to
 * each match from Messages). */
export function parseTinder(json: unknown): Map<string, Counts> {
	const data = json as { Usage?: Record<string, Record<string, unknown>>; Messages?: unknown };
	if (!data?.Usage || typeof data.Usage !== 'object') throw new Error("This isn't Tinder's data.json: it has no Usage.");
	const days = new Map<string, Counts>();
	for (const [key, count] of Object.entries(TINDER_USAGE))
		for (const [day, n] of Object.entries(data.Usage[key] ?? {}))
			if (isDay(day) && typeof n === 'number' && n > 0) bump(days, day.slice(0, 10), count, n);
	if (Array.isArray(data.Messages))
		for (const m of data.Messages as { messages?: { sent_date?: unknown }[] }[]) {
			const first = m?.messages?.map((x) => x?.sent_date).filter(isDay).sort()[0];
			if (first) bump(days, toDay(first), 'convos');
		}
	return days;
}

/** Daily counts from Hinge's matches.json: one entry per person, with your likes, the match,
 * and the chat messages you sent. */
export function parseHinge(json: unknown): Map<string, Counts> {
	if (!Array.isArray(json)) throw new Error("This isn't Hinge's matches.json: it should be a list.");
	const days = new Map<string, Counts>();
	const stamps = (xs: unknown) =>
		(Array.isArray(xs) ? xs : []).map((x) => x?.timestamp).filter(isDay).map(toDay).sort();
	for (const person of json) {
		for (const d of stamps(person?.like)) bump(days, d, 'likes');
		for (const d of stamps(person?.match)) bump(days, d, 'matches');
		const chats = stamps(person?.chats);
		for (const d of chats) bump(days, d, 'sent');
		if (chats.length) bump(days, chats[0], 'convos');
	}
	return days;
}

/** A timestamp's day: ISO with a zone is turned into local time, a bare date is kept as is. */
function toDay(stamp: string) {
	if (!/[zZ]|[+-]\d\d:?\d\d$/.test(stamp)) return stamp.slice(0, 10);
	const t = new Date(stamp);
	return isNaN(+t) ? stamp.slice(0, 10) : isoDate(t);
}

export const isoDate = (d = new Date()) =>
	`${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;

/** Put an export's days in: they replace that app's days, typed-in ones too, from the export's
 * first day to its last. Days outside that range are kept, so an older export never loses newer
 * typed-in days. */
export function addImport(d: Dating, app: App, days: Map<string, Counts>, at = isoDate()) {
	const keys = [...days.keys()].sort();
	if (!keys.length) throw new Error('The file has no days with any activity.');
	const [from, to] = [keys[0], keys.at(-1)!];
	d.days = d.days.filter((x) => x.app !== app || x.day < from || x.day > to);
	for (const day of keys) d.days.push({ app, day, ...days.get(day) });
	d.days.sort((a, b) => a.day.localeCompare(b.day) || a.app.localeCompare(b.app));
	d.imports.push({ app, at, from, to, days: keys.length });
	return { from, to, days: keys.length };
}

/** Add typed-in counts to an app's day. */
export function addManual(d: Dating, app: App, day: string, counts: Counts) {
	let row = d.days.find((x) => x.app === app && x.day === day);
	if (!row) d.days.push((row = { app, day, manual: true }));
	for (const k of COUNTS) if (counts[k]) row[k] = (row[k] ?? 0) + counts[k]!;
	d.days.sort((a, b) => a.day.localeCompare(b.day) || a.app.localeCompare(b.app));
}

export type Filter = { app: App | 'all'; from: string };

export const pick = (days: Day[], f: Filter) => days.filter((x) => (f.app === 'all' || x.app === f.app) && x.day >= f.from);

export function sum(days: Day[]): Record<Count, number> {
	const t = Object.fromEntries(COUNTS.map((k) => [k, 0])) as Record<Count, number>;
	for (const x of days) for (const k of COUNTS) t[k] += x[k] ?? 0;
	return t;
}

/** A share, or null when there is nothing to divide by. */
export const ratio = (a: number, b: number) => (b > 0 ? a / b : null);

/** The rates that matter, from totals and the dates in the same period. */
export function rates(t: Record<Count, number>, dates: DateEntry[]) {
	const first = dates.filter((x) => x.nth === 1).length;
	return {
		// How picky: the share of profiles you liked.
		likeShare: ratio(t.likes, t.likes + t.passes),
		matchRate: ratio(t.matches, t.likes),
		likesPerMatch: ratio(t.likes, t.matches),
		convoRate: ratio(t.convos, t.matches),
		replyRatio: ratio(t.received, t.sent),
		messagesPerMatch: ratio(t.sent + t.received, t.matches),
		dateRate: ratio(first, t.matches),
		secondRate: ratio(dates.filter((x) => x.nth === 2).length, first)
	};
}

/** Likes to second dates, each step with its share of the one before. */
export function funnel(t: Record<Count, number>, dates: DateEntry[]) {
	const steps = [
		['Likes', t.likes],
		['Matches', t.matches],
		['Conversations', t.convos],
		['First dates', dates.filter((x) => x.nth === 1).length],
		['Second dates', dates.filter((x) => x.nth === 2).length]
	] as const;
	return steps.map(([name, n], i) => ({ name, n, of: i ? ratio(n, steps[i - 1][1]) : null }));
}

/** Totals per month (YYYY-MM), oldest first. */
export function byMonth(days: Day[]) {
	const months = new Map<string, Day[]>();
	for (const x of days) months.set(x.day.slice(0, 7), [...(months.get(x.day.slice(0, 7)) ?? []), x]);
	return [...months.keys()].sort().map((month) => ({ month, ...sum(months.get(month)!) }));
}

const WEEKDAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];

/** Likes and matches per weekday, Monday first, for when swiping pays off best. */
export function byWeekday(days: Day[]) {
	const w = WEEKDAYS.map((name) => ({ name, likes: 0, matches: 0, days: 0 }));
	for (const x of days) {
		const i = (new Date(`${x.day}T12:00:00`).getDay() + 6) % 7;
		w[i].likes += x.likes ?? 0;
		w[i].matches += x.matches ?? 0;
		w[i].days++;
	}
	return w.map((x) => ({ ...x, rate: ratio(x.matches, x.likes) }));
}

/** Each profile version with the counts from its first day until the next version of the same
 * app (or today), newest first. */
export function byProfile(d: Dating) {
	const sorted = [...d.profiles].sort((a, b) => a.since.localeCompare(b.since));
	return sorted
		.map((p) => {
			const next = sorted.find((q) => q.app === p.app && q.since > p.since)?.since ?? '9999';
			const days = d.days.filter((x) => x.app === p.app && x.day >= p.since && x.day < next);
			const t = sum(days);
			return { profile: p, until: next === '9999' ? null : next, days: days.length, ...t, matchRate: ratio(t.matches, t.likes) };
		})
		.reverse();
}

/** A polyline for an SVG with viewBox 0 0 300 100; nulls are skipped. */
export function line(values: (number | null)[]) {
	const top = Math.max(...values.map((v) => v ?? 0)) * 1.1 || 1;
	const step = values.length > 1 ? 300 / (values.length - 1) : 0;
	return values
		.map((v, i) => (v === null ? '' : `${i * step},${100 - (v / top) * 100}`))
		.filter(Boolean)
		.join(' ');
}

export const pct = (r: number | null, digits = 1) => (r === null ? '–' : `${(r * 100).toFixed(digits)}%`);
export const num = (r: number | null, digits = 1) => (r === null ? '–' : r.toFixed(digits));
