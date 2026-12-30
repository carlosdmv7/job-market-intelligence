"use client";
import Link from "next/link";
import { useDeferredValue, useEffect, useMemo, useState } from "react";
import { country, LEVEL, number, openFor, pay, plural, REMOTE } from "@/lib/format";
import { isGood, rank, type Ranked } from "@/lib/match";
import { passes } from "@/lib/search";
import type { Catalogue, SiteData } from "@/lib/types";
import { Coverage } from "./Coverage";
import { Filters } from "./Filters";
import { LoadFailed, useMine, useSite } from "./Site";
import { Skills } from "./Skills";

const PAGE = 25;

export function Roles({ initial, good: builtGood }: { initial: SiteData; good: number }) {
  const { data, failed, search } = useSite();
  const site = data ?? initial;
  const mine = useMine(site.catalogue);
  const wanted = useDeferredValue(search);
  const [shown, setShown] = useState(PAGE);
  useEffect(() => setShown(PAGE), [wanted]);

  const ranked = useMemo(
    () => rank(site.roles.filter((r) => passes(r, wanted)), mine, site.catalogue),
    [site, wanted, mine],
  );
  const good = data ? ranked.filter((r) => isGood(r.match)).length : builtGood;
  const total = data ? ranked.length : initial.meta.roles;

  return (
    <>
      <div className="lede">
        <h1>{good ? <>{plural(good, "open data role")} already {good === 1 ? "fits" : "fit"} these skills</> : "No open role is a good fit for these skills yet"}</h1>
        <p>
          Out of {number(total)} open {total === site.meta.roles ? "in Europe today" : "with these filters"}. A role fits when you have at least
          three quarters of the tools its ad asks for.
        </p>
      </div>
      <Skills catalogue={site.catalogue} />
      <Filters roles={data?.roles} />
      {failed && !data && <LoadFailed />}
      {total === 0 && <p className="notice">No open role matches these filters. Clear one to see more.</p>}
      <ol className="roles">
        {ranked.slice(0, shown).map((r) => <Row key={r.role.id} item={r} catalogue={site.catalogue} today={site.meta.last_seen} />)}
      </ol>
      {ranked.length > shown && (
        <button type="button" className="plain more" onClick={() => setShown(shown + PAGE)}>
          Show more <span className="muted">({number(ranked.length - shown)} left)</span>
        </button>
      )}
    </>
  );
}

const MISSING_SHOWN = 4;

function Row({ item: { role, match }, catalogue, today }: { item: Ranked; catalogue: Catalogue; today: string }) {
  const { href } = useSite();
  const names = (list: number[]) => list.map((i) => catalogue.skills[i]!.name);
  const missing = names(match.missing);
  const facts = [
    role.level && LEVEL[role.level], role.remote && REMOTE[role.remote], role.pay && pay(role.pay),
    openFor(role.opened, today),
  ].filter(Boolean);
  return (
    <li>
      <div>
        <h2><Link href={href(`/role/?id=${role.id}`)}>{role.title}</Link></h2>
        <p>{role.company ?? "Company not named"} · {role.country ? `${place(role.place, role.country)}${country(role.country)}` : role.place ?? country()}</p>
        <p className="muted small">{facts.join(" · ")}</p>
      </div>
      <div className="fit">
        <Coverage match={match} />
        {missing.length > 0 && (
          <p className="small muted">Missing {missing.slice(0, MISSING_SHOWN).join(", ")}
            {missing.length > MISSING_SHOWN && ` and ${missing.length - MISSING_SHOWN} more`}</p>
        )}
        {match.asks.length > 0 && !missing.length && <p className="small yes">You have all of them</p>}
      </div>
    </li>
  );
}

/** "Amsterdam, Netherlands" → "Amsterdam, ": the country is written once, in English. */
export function place(raw: string | undefined, code: string): string {
  const city = raw?.split(/[,;|(]/)[0]?.trim();
  if (!city || city.toLowerCase() === country(code).toLowerCase() || /^remote/i.test(city)) return "";
  return `${city}, `;
}
