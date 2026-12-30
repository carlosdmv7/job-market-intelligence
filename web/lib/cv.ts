import type { Catalogue } from "./types";

/** Same rule as the dbt macro jmi_words: whole words, and + and # belong to one. */
const words = (text: string) => ` ${text.replace(/[^\p{L}\p{N}+#]+/gu, " ").trim()} `;

/**
 * The skills a pasted text names. It runs in the browser and nothing is sent.
 *
 * A few names are ordinary words too ("Go", "R"). In an advert the LLM decides;
 * here they count only as an item of a list: "Python, R, SQL".
 */
export function skillsIn(text: string, catalogue: Catalogue): string[] {
  const plain = words(text);
  const lower = plain.toLowerCase();
  const items = new Set(text.split(/[,;|·•/()\n\t:]+/).map((x) => x.trim()));
  const found = new Set<number>();
  for (const [name, skill, match] of catalogue.aliases) {
    const hit = match === "any case" ? lower.includes(words(name).toLowerCase())
      : match === "as written" ? plain.includes(words(name))
        : items.has(name);
    if (hit) found.add(skill);
  }
  return [...found].filter((i) => catalogue.skills[i]?.tool).map((i) => catalogue.skills[i]!.key).sort();
}
