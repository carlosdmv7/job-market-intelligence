// Invented roles in the shape of the real files, so the site can be built and
// tested with no warehouse: node e2e/fixture.mjs
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";

const csv = (name) => {
  const [head, ...rows] = readFileSync(new URL(`../../dbt/jmi/seeds/${name}.csv`, import.meta.url), "utf8").trim().split("\n");
  const keys = head.trim().split(",");
  return rows.map((r) => Object.fromEntries(r.trim().split(",").map((v, i) => [keys[i], v])));
};
// The real skills, so a preset that names one that is gone fails here.
const skills = csv("skills").map((s) => ({ key: s.skill_key, name: s.skill, category: s.category, tool: s.category !== "practice" }))
  .sort((a, b) => (a.key < b.key ? -1 : 1));
const at = (key) => {
  const i = skills.findIndex((s) => s.key === key);
  if (i < 0) throw new Error(`no skill ${key}`);
  return i;
};
const aliases = csv("skill_aliases").filter((a) => a.skill_key && a.match !== "ignored").map((a) => [a.alias, at(a.skill_key), a.match]);

const stacks = [
  ["python", "sql", "dbt", "airflow"], ["python", "sql", "apache-spark", "databricks"], ["sql", "power-bi", "excel"],
  ["python", "sql", "bigquery", "looker"], ["python", "kafka", "terraform", "aws", "docker"],
];
const countries = ["NL", "SE", "DE", "ES", undefined];
const roles = Array.from({ length: 120 }, (_, i) => {
  const read = i % 3 !== 0;
  return {
    id: i.toString(16).padStart(12, "0"), title: i % 2 ? "Data Engineer" : "Senior Data Analyst", company: `Example ${i}`,
    ...(countries[i % 5] ? { country: countries[i % 5] } : {}), place: "Example City", source: "ats", url: "https://example.com/job",
    opened: "2026-12-01", seen: "2026-12-30", written: "en", kind: i % 2 ? "data engineer" : "data analyst",
    ...(read ? { read: true, languages: i % 4 ? ["en"] : ["en", "nl"], remote: "hybrid", level: "senior" } : {}),
    // The last skill is only a plus once the advert is read.
    skills: stacks[i % 5].map((k, n, all) => [at(k), read ? (n === all.length - 1 ? 2 : 1) : 0]),
  };
});
const quotes = Object.fromEntries("0123456789abcdef".split("").map((c) => [c, {}]));
for (const r of roles) quotes[r.id[0]][r.id] = Object.fromEntries(r.skills.map(([i]) => [skills[i].key, `You will work with ${skills[i].name} every day.`]));

const out = new URL("../public/data/", import.meta.url);
mkdirSync(new URL("quotes/", out), { recursive: true });
const write = (name, body) => writeFileSync(new URL(`${name}.json`, out), JSON.stringify(body));
write("roles", roles);
write("skills", { skills, aliases });
write("meta", {
  generated_at: "2026-12-30T10:00:00+00:00", run: "2026-12-30T09:55:00+00:00", last_seen: "2026-12-30", roles: roles.length,
  read: roles.filter((r) => r.read).length, by_source: { ats: roles.length }, boards: { listed: 10, answered: 9 }, checks: { passed: 5, total: 5 },
});
for (const [k, body] of Object.entries(quotes)) write(`quotes/${k}`, body);
