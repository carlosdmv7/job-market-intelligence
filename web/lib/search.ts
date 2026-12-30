import type { Catalogue, Role } from "./types";

/** Everything a visitor can choose. It lives in the address, so every search is a link. */
export interface Search {
  skills: string[];
  kind: string;
  country: string;
  level: string;
  /** Languages the visitor can work in. Empty means any. */
  speaks: string[];
  remote: boolean;
  text: string;
}

export const PRESETS = {
  typical: {
    label: "A typical data engineer",
    skills: ["python", "sql", "apache-spark", "airflow", "dbt", "aws", "snowflake", "docker", "git", "ci-cd"],
  },
  // Only skills listed on the public portfolio.
  carlos: {
    label: "Carlos, who built this",
    skills: [
      "python", "sql", "dax", "bash", "snowflake", "dbt", "duckdb", "power-bi", "streamlit", "microsoft-fabric",
      "aws", "docker", "prefect", "airflow", "azure-devops", "azure-ai-foundry", "git", "github-actions", "ci-cd",
      "rest-apis", "google-gemini", "scikit-learn", "lightgbm", "next-js", "prometheus",
    ],
  },
} as const;

export const EMPTY: Search = {
  skills: [...PRESETS.typical.skills], kind: "", country: "", level: "", speaks: [], remote: false, text: "",
};

export function toQuery(s: Search): string {
  const q = new URLSearchParams();
  if (s.skills.join(".") !== PRESETS.typical.skills.join(".")) q.set("skills", s.skills.join("."));
  if (s.kind) q.set("kind", s.kind);
  if (s.country) q.set("in", s.country);
  if (s.level) q.set("level", s.level);
  if (s.speaks.length) q.set("speaks", s.speaks.join("."));
  if (s.remote) q.set("remote", "1");
  if (s.text) q.set("q", s.text);
  return q.toString();
}

const list = (v: string | null) => [...new Set((v ?? "").split(".").filter(Boolean))].slice(0, 80);

export function fromQuery(query: string): Search {
  const q = new URLSearchParams(query);
  return {
    skills: q.has("skills") ? list(q.get("skills")) : [...PRESETS.typical.skills],
    kind: q.get("kind") ?? "",
    country: q.get("in") ?? "",
    level: q.get("level") ?? "",
    speaks: list(q.get("speaks")),
    remote: q.get("remote") === "1",
    text: (q.get("q") ?? "").slice(0, 80),
  };
}

/** Skills in a shared link that the catalogue does not know are ignored. */
export const positions = (keys: string[], catalogue: Catalogue): Set<number> =>
  new Set(keys.map((k) => catalogue.skills.findIndex((s) => s.key === k)).filter((i) => i >= 0));

/** Countries we collect for on purpose; the rest arrive by chance. */
export const ANYWHERE = "none";

export function passes(role: Role, s: Search): boolean {
  if (s.kind && (role.kind ?? "other") !== s.kind) return false;
  if (s.country && (role.country ?? ANYWHERE) !== s.country) return false;
  if (s.level && role.level !== s.level) return false;
  if (s.remote && !role.remote?.startsWith("remote")) return false;
  if (s.speaks.length) {
    // Until the LLM has read what is required, go by the language it is written in.
    const needed = role.languages ?? (role.written ? [role.written] : []);
    if (!needed.every((l) => s.speaks.includes(l))) return false;
  }
  if (s.text) {
    const hay = `${role.title} ${role.company ?? ""} ${role.place ?? ""}`.toLowerCase();
    if (!s.text.toLowerCase().split(/\s+/).every((w) => hay.includes(w))) return false;
  }
  return true;
}
