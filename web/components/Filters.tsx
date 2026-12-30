"use client";
import { useId, useMemo } from "react";
import { country, KIND, language, LEVEL } from "@/lib/format";
import { ANYWHERE } from "@/lib/search";
import type { Role } from "@/lib/types";
import { useSite } from "./Site";

const SPOKEN = ["en", "nl", "de", "sv", "es", "fr"];

/** One row of filters, the same on Roles and Market. */
export function Filters({ roles, text = true }: { roles?: Role[]; text?: boolean }) {
  const { search, update } = useSite();
  const id = useId();
  const countries = useMemo(() => {
    const n = new Map<string, number>();
    for (const r of roles ?? []) n.set(r.country ?? ANYWHERE, (n.get(r.country ?? ANYWHERE) ?? 0) + 1);
    // A link can name a country with nothing open today. It still has to be seen to be cleared.
    if (search.country && !n.has(search.country)) n.set(search.country, 0);
    return [...n].sort((a, b) => b[1] - a[1]);
  }, [roles, search.country]);
  const narrowed = search.kind || search.country || search.level || search.speaks.length || search.remote || (text && search.text);

  const select = (name: "kind" | "country" | "level", label: string, any: string, options: [string, string][]) => (
    <label htmlFor={`${id}-${name}`}><span className="sr">{label}</span>
      <select id={`${id}-${name}`} value={search[name]} onChange={(e) => update({ [name]: e.target.value })}>
        <option value="">{any}</option>
        {options.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
      </select>
    </label>
  );

  return (
    <div className="filters" role="group" aria-label="Filters">
      {select("kind", "Kind of job", "Any job", Object.entries(KIND))}
      {select("country", "Country", "Any country", countries.map(([c, n]) => [c, `${c === ANYWHERE ? "Europe or remote" : country(c)} (${n})`]))}
      {select("level", "Level", "Any level", Object.entries(LEVEL))}
      <details className="speaks">
        <summary>{search.speaks.length ? `I speak ${search.speaks.map(language).join(", ")}` : "Languages I speak"}</summary>
        <fieldset>
          <legend className="sr">Languages I speak</legend>
          {SPOKEN.map((l) => (
            <label key={l}><input type="checkbox" checked={search.speaks.includes(l)}
              onChange={(e) => update({ speaks: e.target.checked ? [...search.speaks, l] : search.speaks.filter((x) => x !== l) })} /> {language(l)}</label>
          ))}
        </fieldset>
      </details>
      <label className="check"><input type="checkbox" checked={search.remote} onChange={(e) => update({ remote: e.target.checked })} /> Remote</label>
      {text && (
        <label htmlFor={`${id}-q`}><span className="sr">Search title, company or city</span>
          <input id={`${id}-q`} type="search" value={search.text} placeholder="Title, company or city" onChange={(e) => update({ text: e.target.value.slice(0, 80) })} />
        </label>
      )}
      {narrowed ? <button type="button" className="link" onClick={() => update({ kind: "", country: "", level: "", speaks: [], remote: false, text: "" })}>Clear filters</button> : null}
    </div>
  );
}
