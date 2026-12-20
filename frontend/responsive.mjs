import { chromium } from "playwright";
import fs from "node:fs";
import assert from "node:assert/strict";
const b = await chromium.launch({
  channel: "chrome",
  args: ["--enable-unsafe-swiftshader"],
});
fs.mkdirSync("results", { recursive: true });
const ctx = await b.newContext({
  colorScheme: "light",
  reducedMotion: "reduce",
  recordVideo: { dir: "results", size: { width: 430, height: 880 } },
});
const p = await ctx.newPage();
const check = async (width, name) => {
  await p.waitForTimeout(220);
  const extra = await p.evaluate(() =>
    [
      document.documentElement,
      ...document.querySelectorAll(".desk,.view,.content,dialog[open]"),
    ]
      .filter((el) => el.scrollWidth > el.clientWidth + 2)
      .map((e) => [e.className, e.scrollWidth, e.clientWidth]),
  );
  assert.deepEqual(extra, [], width + name + JSON.stringify(extra));
  if (width === 390 || (width === 1440 && name === "hero"))
    await p.screenshot({
      path: "results/" + (width === 390 ? "mobile-" : "") + name + ".jpg",
      quality: 90,
    });
};
try {
  assert.equal(
    (await (await p.request.get("http://127.0.0.1:8766/api/status")).json())
      .browser_fixture,
    true,
  );
  for (const width of [1440, 390, 360, 430, 768, 1024, 1280, 1920]) {
    await p.setViewportSize({ width, height: width === 1440 ? 900 : 844 });
    await p.goto("http://127.0.0.1:8766/");
    await p.waitForTimeout(700);
    await check(width, "hero");
    await p.getByText("Launch MissDesk", { exact: true }).first().click();
    await p.locator(".desk").waitFor();
    await p.goto("http://127.0.0.1:8766/#settings");
    await p.getByLabel("Demo student", { exact: true }).selectOption("Maya");
    await p.goto("http://127.0.0.1:8766/#assistant");
    await check(width, "assistant");
    if (width < 960) {
      await p.getByLabel("Menu", { exact: true }).click();
      await check(width, "menu");
      await p.keyboard.press("Escape");
    }
    for (const page of [
      "appointments",
      "knowledge",
      "agent",
      "evaluation",
      "governance",
      "settings",
    ]) {
      await p.goto("http://127.0.0.1:8766/#" + page);
      await check(width, page);
    }
    console.log(width, "done");
  }
} finally {
  await ctx.close();
  await b.close();
}
