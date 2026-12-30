const regions = new Intl.DisplayNames(["en"], { type: "region" });
const languages = new Intl.DisplayNames(["en"], { type: "language" });

export const country = (code?: string) => (code ? regions.of(code) ?? code : "Anywhere in Europe or remote");
export const language = (code: string) => {
  try { return languages.of(code) ?? code; } catch { return code; }
};
export const number = (n: number) => n.toLocaleString("en-GB");
export const plural = (n: number, one: string, many = `${one}s`) => `${number(n)} ${n === 1 ? one : many}`;
export const percent = (part: number, whole: number) => (whole ? `${Math.round((100 * part) / whole)}%` : "–");

/** Measured from the day the data was read, so a page built yesterday does not lie today. */
export function openFor(opened: string | undefined, today: string): string | null {
  if (!opened) return null;
  const days = Math.round((Date.parse(today) - Date.parse(opened)) / 86_400_000);
  if (days <= 0) return "opened today";
  if (days === 1) return "opened yesterday";
  if (days < 60) return `open ${days} days`;
  if (days < 730) return `open ${Math.round(days / 30.4)} months`;
  return `open ${Math.round(days / 365)} years`;
}

export const day = (iso: string) =>
  new Date(`${iso.slice(0, 10)}T12:00:00Z`).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });

export const REMOTE: Record<string, string> = {
  remote: "Remote", hybrid: "Hybrid", onsite: "On site",
  remote_country_restricted: "Remote, from some countries",
};
export const LEVEL: Record<string, string> = {
  intern: "Internship", junior: "Junior", mid: "Mid", senior: "Senior", lead: "Lead",
  principal: "Staff or principal", manager: "Manager",
};
export const KIND: Record<string, string> = {
  "data engineer": "Data engineer", "analytics engineer": "Analytics engineer", "data analyst": "Data analyst",
  "data scientist": "Data scientist", "ml and ai": "ML and AI", other: "Other data roles",
};
export const CONTRACT: Record<string, string> = {
  full_time: "Full time", part_time: "Part time", contract: "Contract", freelance: "Freelance",
  internship: "Internship", temporary: "Temporary",
};
export const SOURCE: Record<string, string> = {
  ats: "the employer's own job board", jobtech: "Platsbanken (JobTech)", arbeitnow: "Arbeitnow",
  remotive: "Remotive", remoteok: "Remote OK",
};
const PERIOD: Record<string, string> = { year: "a year", month: "a month", day: "a day", hour: "an hour" };

/** "EUR 55000-85000 per-year-salary" → "EUR 55,000–85,000 a year". Anything else stays as posted. */
export function pay(raw: string): string {
  // Two decimals at most: "55.000" is fifty-five thousand, and is left as posted.
  const m = /^([A-Z]{3}) (\d+(?:\.\d{1,2})?)-(\d+(?:\.\d{1,2})?)(?: (?:per-)?(year|month|day|hour)\S*)?$/.exec(raw.trim());
  if (!m) return raw.length > 80 ? `${raw.slice(0, 79)}…` : raw;
  const [low, high] = [m[2]!, m[3]!].map((x) => Math.round(Number(x)).toLocaleString("en-GB"));
  return `${m[1]} ${low === high ? low : `${low}–${high}`}${m[4] ? ` ${PERIOD[m[4]]}` : ""}`;
}
