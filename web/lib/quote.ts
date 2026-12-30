import type { Alias } from "./types";

/** + and # belong to a word, as in the lookup: the C of "C++" is not C. */
const WORD = /[\p{L}\p{N}+#]/u;

/** Where a quote names the skill, by the same rules that found it, or null. */
export function findName(text: string, aliases: Alias[]): [number, number] | null {
  for (const [name, , match] of [...aliases].sort((a, b) => b[0].length - a[0].length)) {
    const [hay, needle] = match === "any case" ? [text.toLowerCase(), name.toLowerCase()] : [text, name];
    for (let at = hay.indexOf(needle); at >= 0; at = hay.indexOf(needle, at + 1)) {
      const end = at + needle.length;
      if (!WORD.test(text[at - 1] ?? "") && !WORD.test(text[end] ?? "")) return [at, end];
    }
  }
  return null;
}
