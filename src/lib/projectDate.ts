import type { CollectionEntry } from "astro:content";

const seasons = ["spring", "summer", "fall", "winter"];

/**
 * Turns a project's `when` ("Fall 2021", "2019 — 2023") into a sortable number.
 * Ranges count from the year they ended, a year with no season counts as the
 * end of that year, and Winter is the last season of its year (December).
 * Projects without a date sort last.
 */
function dateValue(when: string | undefined) {
  const year = when?.match(/\d{4}/g)?.at(-1);
  if (!when || !year) return -Infinity;
  const season = seasons.findIndex((x) => when.toLowerCase().includes(x));
  return Number(year) + (season === -1 ? seasons.length : season) / 10;
}

/** Newest first, then by title for projects with the same date. */
export function sortByDate(projects: CollectionEntry<"projects">[]) {
  return [...projects].sort((a, b) => {
    const [dateA, dateB] = [dateValue(a.data.when), dateValue(b.data.when)];
    return dateA === dateB
      ? a.data.title.localeCompare(b.data.title)
      : dateB - dateA;
  });
}
