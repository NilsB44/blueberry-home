/** "- 2026-10-12 Text" lines from MILESTONES.md; any other line is left out. */
export const parseMilestones = (text: string) =>
	[...text.matchAll(/^- (\d{4}-\d{2}-\d{2}) (.+)$/gm)].map((m) => ({ date: m[1], text: m[2] }));
