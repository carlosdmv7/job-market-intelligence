import type { Catalogue, Meta, Role, SiteData } from "./types";

async function get<T>(file: string): Promise<T> {
  const r = await fetch(`/data/${file}`);
  if (!r.ok) throw new Error(`${file}: HTTP ${r.status}`);
  return r.json() as Promise<T>;
}

let pending: Promise<SiteData> | undefined;

/** One download per visit, shared by every page. A failure can be tried again. */
export function loadSite(): Promise<SiteData> {
  pending ??= Promise.all([get<Role[]>("roles.json"), get<Catalogue>("skills.json"), get<Meta>("meta.json")])
    .then(([roles, catalogue, meta]) => ({ roles, catalogue, meta }))
    .catch((e: unknown) => { pending = undefined; throw e; });
  return pending;
}

/** The sentences of one role's advert that name each skill, by skill key. */
export const loadQuotes = (id: string) =>
  get<Record<string, Record<string, string>>>(`quotes/${id[0]}.json`).then((shard) => shard[id] ?? {});
