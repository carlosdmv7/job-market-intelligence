import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

// Built from e2e/fixture.mjs, or from the real export: nothing here counts roles.
const PAGES = ["", "market/", "how/"];

for (const path of PAGES) {
  test(`/${path} is accessible, fits the screen and has no errors`, async ({ page }) => {
    const errors: string[] = [];
    page.on("pageerror", (e) => errors.push(String(e)));
    page.on("console", (m) => m.type() === "error" && errors.push(m.text()));
    await page.goto(path, { waitUntil: "networkidle" });
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    expect((await new AxeBuilder({ page }).analyze()).violations.map((v) => `${v.id}: ${v.nodes[0]?.html}`)).toEqual([]);
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(page.viewportSize()!.width);
    expect(errors).toEqual([]);
  });
}

test("the best role is on the first screen", async ({ page }) => {
  await page.goto("");
  await expect(page.locator(".roles li").first()).toBeInViewport({ ratio: 1 });
});

test("a role shows the sentence behind each skill, and the way back keeps the search", async ({ page }) => {
  await page.goto("?skills=sql.dbt&in=NL");
  await page.locator(".roles h2 a").first().click();
  await expect(page.locator(".asks blockquote mark").first()).toBeVisible();
  expect((await new AxeBuilder({ page }).analyze()).violations.map((v) => v.id)).toEqual([]);
  await page.getByRole("link", { name: "All roles" }).click();
  await expect(page).toHaveURL(/skills=sql\.dbt&in=NL/);
  await expect(page.locator(".chosen")).toContainText("SQL · dbt");
});

test("a role shared as a link opens on its own, and a closed one says so", async ({ page }) => {
  await page.goto("");
  const link = await page.locator(".roles h2 a").first().getAttribute("href");
  const title = await page.locator(".roles h2 a").first().innerText();
  await page.goto(link!);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(title);
  await page.goto("role/?id=gone");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("This role is no longer open");
});

test("a pasted CV sets the skills, stays in the browser and is remembered", async ({ page }) => {
  await page.goto("", { waitUntil: "networkidle" });
  const sent: string[] = [];
  page.on("request", (r) => sent.push(`${r.url()} ${r.postData() ?? ""}`));
  await page.getByRole("button", { name: "Your own skills" }).click();
  await page.getByLabel("Or paste your CV").fill("Zebra Ltd. Built dbt models on Snowflake, reports in Power BI.");
  await page.getByRole("button", { name: "Use the skills in this text" }).click();
  await expect(page.getByRole("status")).toContainText("Found 3 skills");
  expect(sent.filter((x) => /zebra/i.test(x))).toEqual([]);
  await page.goto("market/");
  await expect(page.locator(".chosen")).toContainText("Power BI");
});

test("adding the suggested skill does what the page promised", async ({ page }) => {
  await page.goto("market/", { waitUntil: "networkidle" });
  const fits = async () => Number(/^[\d,]+/.exec(await page.locator(".lede p").innerText())![0].replace(",", ""));
  const before = await fits();
  const gain = Number((await page.locator(".bars .bar-value").first().innerText()).replace("+", ""));
  await page.getByRole("button", { name: /^Add / }).first().click();
  await expect.poll(fits).toBe(before + gain);
});

test("a failed download can be tried again", async ({ page }) => {
  await page.route("**/data/roles.json", (r) => r.abort(), { times: 1 });
  await page.goto("market/");
  await page.getByRole("button", { name: "Try again" }).click();
  await expect(page.locator(".bars").first()).toBeVisible();
});

test("a link to a country with nothing open shows its filter, and it can be cleared", async ({ page }) => {
  await page.goto("?in=PT");
  await expect(page.getByLabel("Country")).toHaveValue("PT");
  await page.getByRole("button", { name: "Clear filters" }).click();
  await expect(page.locator(".roles li").first()).toBeVisible();
});

test("a CV pasted before the skills have loaded waits for them", async ({ page }) => {
  let release = () => {};
  const held = new Promise<void>((r) => { release = r; });
  await page.route("**/data/skills.json", async (r) => { await held; await r.continue(); });
  await page.goto("");
  await page.getByRole("button", { name: "Your own skills" }).click();
  await page.getByLabel("Or paste your CV").fill("dbt");
  await expect(page.getByRole("button", { name: "Loading the skills…" })).toBeDisabled();
  release();
  await page.getByRole("button", { name: "Use the skills in this text" }).click();
  await expect(page.getByRole("status")).toContainText("Found 1 skill.");
});
