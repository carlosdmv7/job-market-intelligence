import { describe, expect, it } from "vitest";
import { skillsIn } from "./cv";
import { openFor, pay } from "./format";
import { demand, isGood, learnNext, matchRole, rank } from "./match";
import { EMPTY, fromQuery, passes, positions, PRESETS, toQuery } from "./search";
import { findName } from "./quote";
import type { Alias, Catalogue, Need, Role } from "./types";

const names = ["Python", "SQL", "dbt", "Kafka", "Go", "Java", "JavaScript", "Data modeling"];
const catalogue: Catalogue = {
  skills: names.map((name) => ({ key: name.toLowerCase().replace(" ", "-"), name, category: "x", tool: name !== "Data modeling" })),
  aliases: names.map((n, i): Alias => [n, i, n === "Go" ? "needs llm" : "any case"]),
};
const role = (skills: [number, Need][], more: Partial<Role> = {}): Role =>
  ({ id: "a", title: "Data Engineer", source: "ats", seen: "2026-12-30", skills, ...more });
const mine = new Set([0, 1, 2]);

describe("match", () => {
  it("asks for the must-haves once the advert is read", () => {
    const m = matchRole(role([[0, 1], [3, 1], [1, 2], [5, 3]]), mine, catalogue);
    expect(m).toMatchObject({ asks: [0, 3], have: [0], missing: [3], plusHave: [1], sorted: true });
  });
  it("asks for every tool it names until then, and never for a practice", () => {
    expect(matchRole(role([[0, 0], [3, 0], [7, 0]]), mine, catalogue)).toMatchObject({ asks: [0, 3], sorted: false });
  });
  it("trusts nine of ten over one of one, and puts a role with no tools last", () => {
    const wide = role([[0, 0], [1, 0], [2, 0], [3, 0]], { id: "wide" });
    const thin = role([[0, 0]], { id: "thin" });
    const none = role([], { id: "none" });
    expect(rank([none, thin, wide], mine, catalogue).map((r) => r.role.id)).toEqual(["wide", "thin", "none"]);
  });
  it("knows a role that was read and requires no tool from one nobody read", () => {
    const m = matchRole(role([[7, 1], [0, 2], [5, 3], [6, 0]]), mine, catalogue);
    expect(m).toMatchObject({ sorted: true, asks: [], plusHave: [0] });
    const asks = role([[3, 0]], { id: "asks", opened: "2026-01-01" });
    const nothing = role([[7, 1], [0, 2]], { id: "nothing", opened: "2026-12-30" });
    expect(rank([nothing, asks], mine, catalogue).map((r) => r.role.id)).toEqual(["asks", "nothing"]);
  });
  it("does not call a role a good fit on the strength of two tools", () => {
    expect(isGood(matchRole(role([[0, 0], [1, 0]]), mine, catalogue))).toBe(false);
    expect(isGood(matchRole(role([[0, 0], [1, 0], [2, 0]]), mine, catalogue))).toBe(true);
  });
  it("suggests a skill only for the roles it would tip over, and is right about them", () => {
    const roles = [role([[0, 0], [1, 0], [3, 0]]), role([[0, 0], [3, 0], [5, 0], [6, 0]]), role([[0, 0], [1, 0], [2, 0]])];
    const before = rank(roles, mine, catalogue);
    expect(learnNext(before)).toEqual([{ skill: 3, gain: 1 }]);
    const good = (s: Set<number>) => rank(roles, s, catalogue).filter((r) => isGood(r.match)).length;
    expect(good(new Set([...mine, 3])) - good(mine)).toBe(1);
  });
  it("counts demand by role", () => {
    expect(demand([role([[0, 1], [7, 1]]), role([[0, 3]])], catalogue)).toEqual([{ skill: 0, roles: 2 }]);
  });
});

describe("search", () => {
  it("survives the trip through the address", () => {
    const s = { ...EMPTY, skills: ["dbt", "power-bi"], kind: "ml and ai", country: "NL", speaks: ["en", "nl"], remote: true, text: "a&b=c" };
    expect(fromQuery(toQuery(s))).toEqual(s);
    expect(toQuery(EMPTY)).toBe("");
    expect(fromQuery("")).toEqual(EMPTY);
    expect(fromQuery(toQuery({ ...EMPTY, skills: [] })).skills).toEqual([]);
  });
  it("ignores a skill it does not know", () => {
    expect(positions(["dbt", "<script>"], catalogue)).toEqual(new Set([2]));
  });
  it("goes by the languages required, and until they are read by the one it is written in", () => {
    const en = { ...EMPTY, speaks: ["en"] };
    expect(passes(role([], { written: "en", languages: ["en", "nl"] }), en)).toBe(false);
    expect(passes(role([], { written: "nl", languages: ["en"] }), en)).toBe(true);
    expect(passes(role([], { written: "nl" }), en)).toBe(false);
    expect(passes(role([]), en)).toBe(true); // nothing is known, so nothing rules it out
  });
  it("has no repeated skill in a preset", () => {
    for (const p of Object.values(PRESETS)) expect(new Set(p.skills).size).toBe(p.skills.length);
  });
});

describe("cv", () => {
  it("reads whole words only", () => {
    expect(skillsIn("I write JavaScript and SQL.", catalogue)).toEqual(["javascript", "sql"]);
  });
  it("counts an ordinary word only as an item of a list", () => {
    expect(skillsIn("Go to market with Python", catalogue)).toEqual(["python"]);
    expect(skillsIn("Python, Go, SQL", catalogue)).toEqual(["go", "python", "sql"]);
  });
});

describe("format", () => {
  it("writes pay when it knows the shape, and leaves the rest as posted", () => {
    expect(pay("EUR 55000-85000 per-year-salary")).toBe("EUR 55,000–85,000 a year");
    expect(pay("EUR 4512.23-6083.64 month")).toBe("EUR 4,512–6,084 a month");
    expect(pay("EUR 55.000-85.000 year")).toBe("EUR 55.000-85.000 year");
    expect(pay("SEK 1.000.000-1.200.000 year")).toBe("SEK 1.000.000-1.200.000 year");
    expect(pay("€75K – €125K")).toBe("€75K – €125K");
  });
  it("measures from the day the data was read", () => {
    expect(openFor("2026-12-30", "2026-12-30")).toBe("opened today");
    expect(openFor("2026-12-01", "2026-12-30")).toBe("open 29 days");
    expect(openFor(undefined, "2026-12-30")).toBeNull();
  });
});

describe("quote", () => {
  const found = (text: string, ...aliases: Alias[]) => { const r = findName(text, aliases); return r && [text.slice(...r), r[0]]; };
  it("marks the skill and not a word that contains it", () => {
    expect(found("We use JavaScript and Java", ["java", 5, "any case"])).toEqual(["Java", 22]);
    expect(found("Experience with C++ and C", ["C", 0, "needs llm"])).toEqual(["C", 24]);
    expect(found("As we go forward, you will write Go services", ["Go", 4, "needs llm"])).toEqual(["Go", 33]);
    expect(found("Nothing here", ["java", 5, "any case"])).toBeNull();
  });
});
