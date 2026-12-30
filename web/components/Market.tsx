"use client";
import { useMemo, useState } from "react";
import { country, number, percent, plural } from "@/lib/format";
import { demand, isGood, learnNext, rank } from "@/lib/match";
import { passes } from "@/lib/search";
import type { Role, SiteData } from "@/lib/types";
import { Filters } from "./Filters";
import { LoadFailed, useMine, useSite } from "./Site";
import { Skills } from "./Skills";

export function Market() {
  const { data, failed } = useSite();
  if (failed && !data) return <LoadFailed />;
  if (!data) return <><h1>What to learn, and where</h1><p className="notice" role="status">Loading the roles…</p></>;
  return <Ready data={data} />;
}

function Ready({ data: { roles, catalogue } }: { data: SiteData }) {
  const { search, update } = useSite();
  const mine = useMine(catalogue);
  const chosen = useMemo(() => roles.filter((r) => passes(r, { ...search, text: "" })), [roles, search]);
  const ranked = useMemo(() => rank(chosen, mine, catalogue), [chosen, mine, catalogue]);
  const next = useMemo(() => learnNext(ranked).slice(0, 5), [ranked]);
  const good = ranked.filter((r) => isGood(r.match)).length;
  const name = (i: number) => catalogue.skills[i]!.name;
  const best = next[0];

  return (
    <>
      <div className="lede">
        <h1>{best ? `Learn ${name(best.skill)} next: ${plural(best.gain, "more role")} would fit` : "What to learn, and where"}</h1>
        <p>{plural(good, "role")} of {number(chosen.length)} {good === 1 ? "fits" : "fit"} these skills today.</p>
      </div>
      <Skills catalogue={catalogue} />
      <Filters roles={roles} text={false} />
      {!chosen.length ? <p className="notice">No open role matches these filters.</p> : (
        <>
          <section>
            <h2>What each new skill would open</h2>
            {next.length ? (
              <Bars label="Roles each new skill would open" rows={next.map((n) => ({
                key: String(n.skill), name: name(n.skill), value: n.gain, text: `+${number(n.gain)}`, has: false,
                action: { label: `Add ${name(n.skill)}`, run: () => update({ skills: [...search.skills, catalogue.skills[n.skill]!.key] }) },
              }))} />
            ) : <p>No single skill would turn another role into a good fit.</p>}
            <p className="muted small">Each one is counted on its own, on top of the skills above. Add one to see what comes after it.</p>
          </section>
          <InDemand roles={chosen} data={{ catalogue }} mine={mine} />
          <Countries roles={chosen} data={{ catalogue }} />
        </>
      )}
    </>
  );
}

interface BarRow { key: string; name: string; value: number; text: string; has: boolean; action?: { label: string; run: () => void } }

function Bars({ rows, label }: { rows: BarRow[]; label: string }) {
  const top = Math.max(...rows.map((r) => r.value));
  return (
    <ul className="bars" aria-label={label}>
      {rows.map((r) => (
        <li key={r.key}>
          <span className="bar-name">{r.name}</span>
          <span className="track" aria-hidden><i className={r.has ? "on" : ""} style={{ width: `${(100 * r.value) / top}%` }} /></span>
          <span className="bar-value">{r.text}{r.has && <span className="sr"> (you have it)</span>}</span>
          {r.action && <button type="button" className="link" aria-label={r.action.label} onClick={r.action.run}>Add</button>}
        </li>
      ))}
    </ul>
  );
}

const FIRST = 12;

function InDemand({ roles, data: { catalogue }, mine }: { roles: Role[]; data: Pick<SiteData, "catalogue">; mine: ReadonlySet<number> }) {
  const [all, setAll] = useState(false);
  const list = useMemo(() => demand(roles, catalogue), [roles, catalogue]);
  // A share of the adverts that say what they use. One that names no tool says nothing about demand.
  const telling = roles.filter((r) => r.skills?.some(([i]) => catalogue.skills[i]?.tool)).length;
  if (!list.length) return null;
  const top = list[0]!;
  return (
    <section>
      <h2>{catalogue.skills[top.skill]!.name} is in {percent(top.roles, telling)} of the ads that name their tools</h2>
      <p className="key small"><span><i className="on" /> You have it</span><span><i /> You do not</span></p>
      <Bars label="Tools by share of ads" rows={list.slice(0, all ? 40 : FIRST).map((d) => ({
        key: String(d.skill), name: catalogue.skills[d.skill]!.name, value: d.roles, text: percent(d.roles, telling), has: mine.has(d.skill),
      }))} />
      {list.length > FIRST && <button type="button" className="plain" onClick={() => setAll(!all)}>{all ? "Show fewer" : "Show more tools"}</button>}
      <p className="muted small">{plural(telling, "ad")} of {number(roles.length)} name at least one tool.</p>
    </section>
  );
}

/** Fewer roles than this, and a share of them is noise. */
const ENOUGH = 15;

function Countries({ roles, data: { catalogue } }: { roles: Role[]; data: Pick<SiteData, "catalogue"> }) {
  const rows = useMemo(() => {
    const by = new Map<string, Role[]>();
    for (const r of roles) if (r.country) by.set(r.country, [...(by.get(r.country) ?? []), r]);
    const everywhere = new Map(demand(roles, catalogue).map((d) => [d.skill, d.roles / roles.length]));
    return [...by].filter(([, list]) => list.length >= ENOUGH).map(([code, list]) => {
      const read = list.filter((r) => r.languages);
      const own = demand(list, catalogue).filter((d) => d.roles >= 5)
        .map((d) => ({ ...d, lift: d.roles / list.length - (everywhere.get(d.skill) ?? 0) }))
        .sort((a, b) => b.lift - a.lift).slice(0, 3).filter((d) => d.lift > 0);
      return { code, roles: list.length, read: read.length, english: read.filter((r) => r.languages!.every((l) => l === "en")).length, own };
    }).sort((a, b) => b.roles - a.roles);
  }, [roles, catalogue]);
  if (rows.length < 2) return null;
  const languages = rows.some((r) => r.read >= ENOUGH);
  return (
    <section>
      <h2>{languages ? "Where English is enough, and what each country asks for more" : "What each country asks for more"}</h2>
      <div className="scroll" tabIndex={0} role="region" aria-label="Countries compared">
        <table>
          <thead><tr><th scope="col">Country</th>{languages && <th scope="col">English is enough</th>}<th scope="col">More common there than elsewhere</th></tr></thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.code}>
                <th scope="row">{country(r.code)}</th>
                {languages && <td>{r.read >= ENOUGH ? <><b>{percent(r.english, r.read)}</b> <span className="muted small">of {r.read} read</span></> : <span className="muted small">{r.read ? `Only ${r.read} read so far` : "Not read yet"}</span>}</td>}
                <td>{r.own.map((d) => catalogue.skills[d.skill]!.name).join(", ") || "–"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="muted small">
        Countries are compared by shares, not totals: how many roles we see depends on which employers and job boards we read there.
      </p>
    </section>
  );
}
