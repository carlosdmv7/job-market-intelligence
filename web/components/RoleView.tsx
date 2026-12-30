"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { loadQuotes } from "@/lib/data";
import { CONTRACT, country, language, LEVEL, openFor, pay, REMOTE, SOURCE } from "@/lib/format";
import { matchRole } from "@/lib/match";
import type { Need, Role, SiteData } from "@/lib/types";
import { Coverage } from "./Coverage";
import { place } from "./Roles";
import { LoadFailed, useMine, useSite } from "./Site";

export function RoleView() {
  const { data, failed, href } = useSite();
  const [id, setId] = useState<string | null>();
  useEffect(() => setId(new URLSearchParams(window.location.search).get("id")), []);
  const role = data?.roles.find((r) => r.id === id);

  if (failed && !data) return <LoadFailed />;
  if (!data || id === undefined) return <p className="notice" role="status">Loading the role…</p>;
  if (!role) {
    return (
      <div className="lede">
        <h1>This role is no longer open</h1>
        <p>It was taken down, or the link is incomplete. <Link href={href("/")}>See the roles open now</Link></p>
      </div>
    );
  }
  return <Detail role={role} data={data} />;
}

/** The words of the quote that name the skill, so the eye finds them. */
function Quote({ text, names }: { text: string; names: string[] }) {
  const lower = text.toLowerCase();
  for (const name of names) {
    const at = lower.indexOf(name.toLowerCase());
    const end = at + name.length;
    // Not the "java" of "javascript".
    if (at < 0 || /[\p{L}\p{N}]/u.test(text[end] ?? "") || /[\p{L}\p{N}]/u.test(text[at - 1] ?? "")) continue;
    return <blockquote>{text.slice(0, at)}<mark>{text.slice(at, end)}</mark>{text.slice(end)}</blockquote>;
  }
  return <blockquote>{text}</blockquote>;
}

const GROUPS: [Need, string][] = [
  [1, "Must have"], [2, "Nice to have"], [0, "Named in the ad"], [3, "Also mentioned"],
];

function Detail({ role, data: { catalogue, meta } }: { role: Role; data: SiteData }) {
  const { href } = useSite();
  const mine = useMine(catalogue);
  const match = matchRole(role, mine, catalogue);
  const [quotes, setQuotes] = useState<Record<string, string>>();
  useEffect(() => { loadQuotes(role.id).then(setQuotes, () => setQuotes({})); }, [role.id]);

  // What you have, what you miss, then the practices, which a CV neither has nor lacks.
  const order = (i: number) => (catalogue.skills[i]!.tool ? 1 + Number(mine.has(i)) : 0);
  const names = (i: number) => catalogue.aliases.filter(([, s]) => s === i).map(([n]) => n).sort((a, b) => b.length - a.length);

  const facts: [string, string][] = [
    ["Level", role.level ? LEVEL[role.level] ?? role.level : "Not stated"],
    ["Where", role.remote ? REMOTE[role.remote] ?? role.remote : role.read ? "Not stated" : "Not read yet"],
    ["Languages you need", role.languages?.map(language).join(", ") ?? (role.read ? "Not stated" : "Not read yet")],
    ["Written in", role.written ? language(role.written) : "Not known"],
    ["Pay", role.pay ? pay(role.pay) : "Not in the listing"],
    ...(role.contract ? [["Contract", CONTRACT[role.contract] ?? role.contract] as [string, string]] : []),
  ];

  return (
    <article className="role">
      <p className="back"><Link href={href("/")}>← All roles</Link></p>
      <header>
        <h1>{role.title}</h1>
        <p>{role.company ?? "Company not named"} · {role.country ? `${place(role.place, role.country)}${country(role.country)}` : role.place ?? country()}
          {openFor(role.opened, meta.last_seen) && ` · ${openFor(role.opened, meta.last_seen)}`}</p>
        <Coverage match={match} />
        {role.url && <a className="primary" href={role.url} rel="noopener noreferrer">Read the full ad</a>}
        <p className="muted small">From {SOURCE[role.source] ?? role.source}. Please apply there.</p>
      </header>

      <dl className="facts">{facts.map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>

      <section>
        <h2>What it asks for</h2>
        {!role.skills && <p>The ad names no skill this site knows.</p>}
        {role.skills && !match.sorted && (
          <p className="muted">These are the skills the ad names. Which ones are must-haves has not been read yet.</p>
        )}
        {GROUPS.map(([need, title]) => {
          const list = (role.skills ?? []).filter(([, n]) => n === need).map(([i]) => i)
            .sort((a, b) => order(b) - order(a));
          if (!list.length) return null;
          return (
            <div key={need}>
              {(match.sorted || need !== 0) && <h3>{title}</h3>}
              <ul className="asks">
                {list.map((i) => {
                  const s = catalogue.skills[i]!;
                  const has = mine.has(i);
                  return (
                    <li key={s.key} className={!s.tool ? "practice" : has ? "has" : ""}>
                      <p><b>{s.name}</b> {s.tool && <span className="small">{has ? "you have it" : "missing"}</span>}</p>
                      {quotes?.[s.key] && <Quote text={quotes[s.key]!} names={names(i)} />}
                    </li>
                  );
                })}
              </ul>
            </div>
          );
        })}
      </section>
    </article>
  );
}
