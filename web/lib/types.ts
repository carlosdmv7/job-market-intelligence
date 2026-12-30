/** The files written by orchestration/jmi_flows/export_site.py. */

/** 0 not read yet, 1 must have, 2 nice to have, 3 only mentioned. */
export type Need = 0 | 1 | 2 | 3;

/** A key that is missing means the fact is not known, never "no". */
export interface Role {
  id: string;
  title: string;
  company?: string;
  country?: string;
  place?: string;
  source: string;
  url?: string;
  opened?: string;
  seen: string;
  pay?: string;
  /** The language the advert is written in. */
  written?: string;
  /** The LLM has read it. */
  read?: true;
  kind?: string;
  level?: string;
  contract?: string;
  remote?: string;
  /** Languages the job requires. */
  languages?: string[];
  /** Position in the catalogue, and how much it is needed. */
  skills?: [number, Need][];
}

export interface Skill { key: string; name: string; category: string; tool: boolean }
export type Alias = [name: string, skill: number, match: "any case" | "as written" | "needs llm"];
export interface Catalogue { skills: Skill[]; aliases: Alias[] }

export interface Meta {
  generated_at: string;
  run: string | null;
  last_seen: string;
  roles: number;
  read: number;
  by_source: Record<string, number>;
  boards: { listed: number; answered: number };
  checks: { passed: number; total: number } | null;
}

export interface SiteData { roles: Role[]; catalogue: Catalogue; meta: Meta }
