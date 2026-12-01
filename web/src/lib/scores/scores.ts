/** The shared high-score boards. A new game adds its board to BOARDS in the API. */

export type Entry = { name: string; score: number; tiebreak: number; mine: boolean };
export type Board = { top: Entry[]; best: number | null };

export const TOP = 10;

/** Would this game make the top ten? Ties keep the earlier game ahead. */
export function qualifies(top: Entry[], score: number, tiebreak = 0): boolean {
	if (score <= 0) return false;
	if (top.length < TOP) return true;
	const last = top[top.length - 1];
	return score > last.score || (score === last.score && tiebreak > last.tiebreak);
}
