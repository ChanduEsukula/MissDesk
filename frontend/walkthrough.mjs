import { chromium } from "playwright";
import assert from "node:assert/strict";
const b = await chromium.launch({
  channel: "chrome",
  args: ["--disable-webgl"],
});
const ctx = await b.newContext({
  viewport: { width: 1440, height: 900 },
  colorScheme: "light",
  recordVideo: { dir: "results", size: { width: 1280, height: 800 } },
});
const p = await ctx.newPage();
const origin = "http://127.0.0.1:8766/";
const click = (name) =>
  p.getByRole("button", { name, exact: true }).first().click({ timeout: 5000 });
const snap = async (name) => {
  await p.waitForTimeout(600);
  await p.screenshot({ path: "results/" + name + ".jpg", quality: 90 });
};
try {
  assert.equal(
    (await (await p.request.get(origin + "api/status")).json()).browser_fixture,
    true,
  );
  await p.goto(origin);
  await p.locator(".fallback").waitFor();
  assert.equal(await p.locator("canvas").count(), 0);
  await snap("fallback");
  await p.getByText("Launch MissDesk", { exact: true }).first().click();
  await click("Knowledge Base");
  await p
    .getByPlaceholder("Search titles, programs, previews")
    .fill("Policy 205");
  await p.locator(".view .line").first().click();
  await snap("document");
  await p.keyboard.press("Escape");
  await click("Agent Intelligence");
  await p.getByLabel("Recorded execution").selectOption({ index: 1 });
  await click("Next");
  await p
    .locator(".trace .note")
    .evaluate((el) => el.scrollIntoView({ block: "center" }));
  await snap("inspector");
  await click("Play recording");
  await p.waitForTimeout(2400);
  await click("Activity & Audit");
  await snap("audit");
  await p.keyboard.press("Meta+k");
  await p.locator("dialog input").fill("Evaluation");
  await p.locator("dialog .line").first().click();
  await p.locator(".series").scrollIntoViewIfNeeded();
  await p.locator(".series button").last().hover();
  await snap("latency");
  await p.setViewportSize({ width: 390, height: 844 });
  await p.goto(origin + "#agent");
  await click("Fit");
  await snap("mobile-agent");
} finally {
  await ctx.close();
  await b.close();
  console.log(await p.video().path());
}
