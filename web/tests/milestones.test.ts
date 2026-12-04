import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { parseMilestones } from "../src/lib/milestones.ts";

test("every milestone in MILESTONES.md shows on the home page", () => {
  // A reformat once left the home page with no milestones at all.
  const text = readFileSync(
    new URL("../../MILESTONES.md", import.meta.url),
    "utf8",
  );
  const entries = text.split("\n").filter((line) => line.startsWith("- "));
  assert.ok(entries.length > 0);
  assert.equal(parseMilestones(text).length, entries.length);
});
