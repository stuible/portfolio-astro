/**
 * Minutes to read a project writeup: its tl;dr plus its MDX body, with
 * comments, imports, code and markup dropped before counting words, at an
 * average 230 words a minute. Shared by the project page and the story images.
 */
export function readMinutes(
  tldr: string | undefined,
  body: string | undefined
) {
  const prose = [tldr ?? "", body ?? ""]
    // A newline, so an import on the body's first line still starts a line
    .join("\n")
    .replace(/\{\/\*[\s\S]*?\*\/\}/g, " ")
    .replace(/^(import|export) .*$/gm, " ")
    .replace(/```[\s\S]*?```/g, " ")
    .replace(/<[^>]+>/g, " ")
    .replace(/[#*_>`[\]()|-]/g, " ");
  const words = prose.split(/\s+/).filter((word) => /\w/.test(word)).length;
  return Math.max(1, Math.round(words / 230));
}
