import type { Metadata } from "next";
import { meta } from "@/lib/build";
import { day, number, percent, plural, SOURCE } from "@/lib/format";

export const metadata: Metadata = {
  title: "How it works",
  description: "Where the roles come from, what is looked up and what a language model reads, and what this site cannot tell you.",
};

const CODE = "https://github.com/carlosdmv7/job-market-intelligence";
const STEPS: [string, string][] = [
  ["Read", "Every day: employers' own job boards, in full, and the free feeds of public job sites."],
  ["Look up", "A list of known skills is searched in each ad. Every match keeps the sentence it came from."],
  ["Ask", "A language model reads what needs judgement: must-have or nice to have, level, languages."],
  ["Test", "dbt builds the tables in MotherDuck and checks them. If the build fails, nothing is published."],
  ["Publish", "The open roles become a small file. Your browser does the matching."],
];
const DECISIONS: [string, string, string][] = [
  ["Skills are looked up, not guessed", "The model used to list the skills, and some were not in the ad. Now a skill counts only if the ad's own words name it, so each one has a quote.", "0015-skills-are-looked-up-in-the-advert.md"],
  ["Closed means the board was read without it", "A role that disappears may be filled, or the site may just be down. Only a board that answered can close a role.", "0017-closed-means-the-board-was-read-without-it.md"],
  ["No server", "All open roles fit in a file smaller than a photo. So there is no database to expose, nothing to keep awake, and your CV never leaves your device.", "0018-a-static-site-on-cloudflare.md"],
];

export default function Page() {
  const m = meta();
  return (
    <div className="how">
      <div className="lede">
        <h1>Every requirement links back to the ad it came from</h1>
        <p>{number(m.roles)} open data roles, last read on {day(m.last_seen)}. {m.read ? `The model has read ${percent(m.read, m.roles)} of them; the rest say “not read yet”.` : "The model has just started reading them, so must-haves and languages still say “not read yet”."}</p>
      </div>
      <section>
        <h2>From job board to this page</h2>
        <ol className="steps">{STEPS.map(([t, d]) => <li key={t}><h3>{t}</h3><p>{d}</p></li>)}</ol>
        {m.checks && <p className="muted small">Last build: {m.checks.passed} of {m.checks.total} data tests passed.</p>}
      </section>
      <section>
        <h2>Where the roles come from</h2>
        <table>
          <thead><tr><th scope="col">Source</th><th scope="col">Open data roles</th></tr></thead>
          <tbody>{Object.entries(m.by_source).map(([s, n]) => (
            <tr key={s}><th scope="row">{s === "ats" ? "Employers' own job boards" : SOURCE[s] ?? s}</th><td>{number(n)}</td></tr>
          ))}</tbody>
        </table>
        <p>{plural(m.boards.listed, "employer board")} on the list, {number(m.boards.answered)} of them answered in the last run.</p>
      </section>
      <section>
        <h2>What it cannot tell you</h2>
        <ul>
          <li><b>How big the market is.</b> This is a sample of employers and sites, and it leans towards technology companies.</li>
          <li><b>That a skill is not needed.</b> An ad may simply not name it.</li>
          <li><b>Pay, most of the time.</b> Few ads state it, so there is no pay chart.</li>
        </ul>
        <p>The model also makes mistakes. When something matters, read the ad.</p>
      </section>
      <section>
        <h2>Three decisions behind it</h2>
        {DECISIONS.map(([t, d, file]) => (
          <div key={file} className="decision"><h3>{t}</h3><p>{d} <a href={`${CODE}/blob/main/docs/adr/${file}`}>Read why<span className="sr">: {t}</span></a></p></div>
        ))}
        <p><a href={CODE}>All the code is on GitHub</a></p>
      </section>
    </div>
  );
}
