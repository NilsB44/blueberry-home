import type { EarnedOn } from './economy.ts';

export type EarnApp = 'earnapp' | 'honeygain';

const days = (a: string, b: string) => (Date.parse(b) - Date.parse(a)) / 86_400_000;

/** The log with today's totals in it: a second entry on the same day replaces the first. */
export function withEntry(log: EarnedOn[], entry: EarnedOn): EarnedOn[] {
	return [...log.filter((x) => x.day !== entry.day), entry].sort((a, b) => a.day.localeCompare(b.day));
}

/** What an app has made a week on average, from its first total to its last. null: too few days. */
export function weekly(log: EarnedOn[], app: EarnApp): number | null {
	if (log.length < 2) return null;
	const first = log[0];
	const last = log.at(-1)!;
	const span = days(first.day, last.day);
	return span > 0 ? ((last[app] - first[app]) / span) * 7 : null;
}

/** What an app made a week between each total and the one before (null for the first). */
export function perWeek(log: EarnedOn[], app: EarnApp): (number | null)[] {
	return log.map((x, i) => {
		const span = i ? days(log[i - 1].day, x.day) : 0;
		return span > 0 ? ((x[app] - log[i - 1][app]) / span) * 7 : null;
	});
}
