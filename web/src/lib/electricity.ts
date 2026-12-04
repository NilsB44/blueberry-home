// A price slot from /electricity: when it starts (ISO, Swedish time) and its spot price in SEK/kWh.
export type Slot = { start: string; sek: number };

const minutes = (iso: string) => Number(iso.slice(11, 13)) * 60 + Number(iso.slice(14, 16));
const clock = (m: number) => `${String(Math.floor(m / 60) % 24).padStart(2, '0')}:${String(m % 60).padStart(2, '0')}`;

/** When slot i runs, like "14:00–15:00": slots are an hour or 15 minutes, all the same length. */
export function slotSpan(slots: Slot[], i: number): string {
	const step = slots.length > 1 ? minutes(slots[1].start) - minutes(slots[0].start) : 60;
	const start = minutes(slots[i].start);
	return `${clock(start)}–${clock(start + step)}`;
}

/** The bar under a point a fraction (0 to 1) of the way across a chart of n bars. */
export const slotAt = (fraction: number, n: number) => Math.max(0, Math.min(n - 1, Math.floor(fraction * n)));
