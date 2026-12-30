"use client";
import { useId, useMemo, useState } from "react";
import { skillsIn } from "@/lib/cv";
import { plural } from "@/lib/format";
import { PRESETS } from "@/lib/search";
import type { Catalogue } from "@/lib/types";
import { useSite } from "./Site";

const same = (a: readonly string[], b: readonly string[]) =>
  a.length === b.length && a.every((x) => b.includes(x));

/** Whose skills the roles are ranked for. */
export function Skills({ catalogue }: { catalogue: Catalogue }) {
  const { search, update } = useSite();
  const [open, setOpen] = useState(false);
  const panel = useId();
  const preset = Object.entries(PRESETS).find(([, p]) => same(p.skills, search.skills))?.[0];
  const name = (key: string) => catalogue.skills.find((s) => s.key === key)?.name;
  const known = search.skills.filter(name);

  return (
    <section className="skills" aria-label="Skills">
      <div className="who">
        <span className="who-label" id={`${panel}-w`}>Ranked for</span>
        <div className="switch" role="group" aria-labelledby={`${panel}-w`}>
          {Object.entries(PRESETS).map(([key, p]) => (
            <button key={key} type="button" aria-pressed={preset === key}
              onClick={() => update({ skills: [...p.skills] })}>{p.label}</button>
          ))}
          <button type="button" aria-pressed={!preset} aria-expanded={open} aria-controls={panel}
            onClick={() => setOpen(!open)}>{preset ? "Your own skills" : `You, ${plural(known.length, "skill")}`}</button>
        </div>
      </div>
      <p className="chosen">
        {known.length ? known.map(name).join(" · ") : "No skills chosen yet."}{" "}
        {!open && <button type="button" className="link" onClick={() => setOpen(true)}>Change</button>}
      </p>
      <div id={panel} hidden={!open}>
        {open && <Editor catalogue={catalogue} close={() => setOpen(false)} />}
      </div>
    </section>
  );
}

function Editor({ catalogue, close }: { catalogue: Catalogue; close: () => void }) {
  const { search, update } = useSite();
  const [typed, setTyped] = useState("");
  const [cv, setCv] = useState("");
  const [found, setFound] = useState<number>();
  const id = useId();
  const mine = new Set(search.skills);

  const options = useMemo(() => {
    const t = typed.trim().toLowerCase();
    if (!t) return [];
    const starts = (n: string) => Number(!n.toLowerCase().startsWith(t));
    return catalogue.skills
      .filter((s) => s.tool && !search.skills.includes(s.key) && s.name.toLowerCase().includes(t))
      .sort((a, b) => starts(a.name) - starts(b.name) || a.name.localeCompare(b.name)).slice(0, 8);
  }, [typed, catalogue, search.skills]);

  const add = (key: string) => { update({ skills: [...search.skills, key] }); setTyped(""); };

  return (
    <div className="editor">
      <ul className="chips" aria-label="Your skills">
        {catalogue.skills.filter((s) => mine.has(s.key)).map((s) => (
          <li key={s.key}>
            <button type="button" aria-label={`Remove ${s.name}`}
              onClick={() => update({ skills: search.skills.filter((k) => k !== s.key) })}>{s.name} <span aria-hidden>×</span></button>
          </li>
        ))}
      </ul>
      <form onSubmit={(e) => { e.preventDefault(); if (options[0]) add(options[0].key); }}>
        <label htmlFor={`${id}-add`}>Add a skill</label>
        <input id={`${id}-add`} value={typed} onChange={(e) => setTyped(e.target.value)} autoComplete="off" placeholder="Terraform, Kafka, Looker…" />
      </form>
      {typed.trim() && (
        <ul className="chips add" aria-label="Matching skills">
          {options.map((s) => <li key={s.key}><button type="button" aria-label={`Add ${s.name}`} onClick={() => add(s.key)}>+ {s.name}</button></li>)}
          {!options.length && <li className="muted">Not a skill this site knows.</li>}
        </ul>
      )}
      <label htmlFor={`${id}-cv`}>Or paste your CV</label>
      <textarea id={`${id}-cv`} rows={3} value={cv} onChange={(e) => setCv(e.target.value)} aria-describedby={`${id}-n`} />
      <p className="muted small" id={`${id}-n`}>It is read here, in your browser, and never sent anywhere.</p>
      <div className="actions">
        <button type="button" className="primary" disabled={!cv.trim() || !catalogue.aliases.length} onClick={() => {
          const skills = skillsIn(cv, catalogue);
          setFound(skills.length);
          if (skills.length) update({ skills });
        }}>{catalogue.aliases.length ? "Use the skills in this text" : "Loading the skills…"}</button>
        <button type="button" className="plain" onClick={() => update({ skills: [] })}>Remove all</button>
        <button type="button" className="plain" onClick={close}>Done</button>
      </div>
      <p role="status" className="small">
        {found === undefined ? "" : found ? `Found ${plural(found, "skill")}. Remove any that are wrong.` : "No skill found in that text."}
      </p>
    </div>
  );
}
