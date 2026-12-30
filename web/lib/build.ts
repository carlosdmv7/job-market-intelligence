import { readFileSync } from "node:fs";
import { join } from "node:path";
import { rank } from "./match";
import { EMPTY, positions } from "./search";
import type { Catalogue, Meta, Role, SiteData } from "./types";

/** Read while the site is built, so the first screen is in the HTML itself. */
const file = <T,>(name: string) =>
  JSON.parse(readFileSync(join(process.cwd(), "public", "data", name), "utf8")) as T;

export const meta = () => file<Meta>("meta.json");

const FIRST_SCREEN = 8;

/** What the home page shows before the data arrives: the same rows, only fewer. */
export function firstScreen() {
  const all = file<Role[]>("roles.json");
  const catalogue = { ...file<Catalogue>("skills.json"), aliases: [] };
  const ranked = rank(all, positions(EMPTY.skills, catalogue), catalogue);
  const site: SiteData = { roles: ranked.slice(0, FIRST_SCREEN).map((r) => r.role), catalogue, meta: meta() };
  return { site, ranked };
}
