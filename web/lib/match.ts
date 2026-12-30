import type { Catalogue, Need, Role } from "./types";

/** What one role asks for, against one person's skills. All are catalogue positions. */
export interface Match {
  /** What the role needs: its must-haves, or every tool it names while nobody has read which are musts. */
  asks: number[];
  have: number[];
  missing: number[];
  plusHave: number[];
  plusMissing: number[];
  /** The advert was read, so must-haves are told apart from the rest. */
  sorted: boolean;
  score: number;
}

/** A good match has at least this share of what the role asks for... */
export const GOOD_SHARE = 0.75;
/** ...and the role names enough tools for the share to mean something. */
export const GOOD_MIN_TOOLS = 3;

/**
 * A tool nobody named. One tool out of one is thinner evidence than nine out of
 * ten, so every role is scored as if it asked for one more.
 */
const UNNAMED = 1;
/** Nice-to-haves only order roles that are otherwise equal. */
const PLUS_WEIGHT = 0.05;

export function matchRole(role: Role, mine: ReadonlySet<number>, catalogue: Catalogue): Match {
  const tools = (role.skills ?? []).filter(([i]) => catalogue.skills[i]?.tool);
  const of = (need: Need) => tools.filter(([, n]) => n === need).map(([i]) => i);
  const musts = of(1);
  // Any answer counts, a practice's too: a role can be read and require no tool.
  const sorted = (role.skills ?? []).some(([, need]) => need !== 0);
  // "Mentioned" is left out: often the company's own story. It is shown on the role's page.
  const asks = sorted ? musts : of(0);
  const plus = of(2);
  const have = asks.filter((i) => mine.has(i));
  const plusHave = plus.filter((i) => mine.has(i));
  return {
    asks, have, sorted, plusHave,
    missing: asks.filter((i) => !mine.has(i)),
    plusMissing: plus.filter((i) => !mine.has(i)),
    score: have.length / (asks.length + UNNAMED)
      + (plus.length ? PLUS_WEIGHT * (plusHave.length / plus.length) : 0),
  };
}

export const isGood = (m: Match, extra = 0) =>
  m.asks.length >= GOOD_MIN_TOOLS && (m.have.length + extra) / m.asks.length >= GOOD_SHARE;

export interface Ranked { role: Role; match: Match }

/** Best first. Ties go to the newest. Roles with no tool to compare go last. */
export function rank(roles: Role[], mine: ReadonlySet<number>, catalogue: Catalogue): Ranked[] {
  return roles
    .map((role) => ({ role, match: matchRole(role, mine, catalogue) }))
    .sort((a, b) =>
      Number(b.match.asks.length > 0) - Number(a.match.asks.length > 0)
      || b.match.score - a.match.score
      || (b.role.opened ?? "").localeCompare(a.role.opened ?? "")
      || a.role.id.localeCompare(b.role.id));
}

export interface NextSkill { skill: number; gain: number }

/** The skills that would turn the most roles into good matches, one at a time. */
export function learnNext(ranked: Ranked[]): NextSkill[] {
  const gains = new Map<number, number>();
  for (const { match } of ranked) {
    if (isGood(match) || !isGood(match, 1)) continue;
    for (const skill of match.missing) gains.set(skill, (gains.get(skill) ?? 0) + 1);
  }
  return [...gains].map(([skill, gain]) => ({ skill, gain }))
    .sort((a, b) => b.gain - a.gain || a.skill - b.skill);
}

export interface Demand { skill: number; roles: number }

/** How many roles name each tool, most first. */
export function demand(roles: Role[], catalogue: Catalogue): Demand[] {
  const counts = new Map<number, number>();
  for (const role of roles) {
    for (const [i] of role.skills ?? []) {
      if (catalogue.skills[i]?.tool) counts.set(i, (counts.get(i) ?? 0) + 1);
    }
  }
  return [...counts].map(([skill, n]) => ({ skill, roles: n }))
    .sort((a, b) => b.roles - a.roles || a.skill - b.skill);
}
