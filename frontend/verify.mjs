import { chromium } from "playwright";
import { AxeBuilder } from "@axe-core/playwright";
import assert from "node:assert/strict";
import fs from "node:fs";
const origin = "http://127.0.0.1:8766";
const b = await chromium.launch({
  channel: "chrome",
  args: ["--enable-unsafe-swiftshader"],
});
const ctx = await b.newContext({
  viewport: { width: 1440, height: 900 },
  colorScheme: "light",
});
const p = await ctx.newPage(),
  errors = [];
p.on("pageerror", (e) => errors.push(e.message));
p.on("console", (m) => {
  if (m.type() === "error") errors.push(m.text());
});
p.on("response", (r) => {
  if (r.status() >= 400) errors.push(r.url() + " " + r.status());
});
p.on("requestfailed", (r) => errors.push(r.url()));
fs.mkdirSync("results", { recursive: true });
const wait = (n) => p.waitForTimeout(n),
  snap = async (name) => {
    await wait(550);
    await p.screenshot({ path: "results/" + name + ".jpg", quality: 88 });
    console.log(name, errors);
  };
const btn = (name) => p.getByRole("button", { name, exact: true }),
  click = async (name) => btn(name).first().click({ timeout: 4500 }),
  go = async (page) => {
    await p.goto(origin + "/#" + page);
    await wait(400);
  };
const audit = async () =>
  console.log(
    "axe",
    JSON.stringify(
      (
        await new AxeBuilder({ page: p })
          .withTags(["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"])
          .analyze()
      ).violations.map((v) => [v.id, v.nodes.map((n) => n.target).slice(0, 4)]),
    ),
  );
try {
  const status = await (await p.request.get(origin + "/api/status")).json();
  assert.equal(status.browser_fixture, true);
  assert.equal(status.google.mode, "test");
  assert.equal(status.google.configured_mode, "test");
  if (!process.env.FLOW) {
    await p.goto(origin);
    await wait(1200);
    await snap("hero");
    console.log(
      await p.evaluate(() =>
        performance.getEntriesByType("paint").map((e) => [e.name, e.startTime]),
      ),
    );
    await audit();
    await go("part1");
    await click("03 Verify");
    await snap("story");
    await go("assistant");
    await snap("assistant");
    await audit();
    await click("Switch theme");
    await snap("dark");
    await audit();
    await click("Switch theme");
    await p.keyboard.press("Control+k");
    await snap("commands");
    assert(await p.locator("dialog").isVisible());
    await p.keyboard.press("Escape");
    for (const page of [
      "knowledge",
      "evaluation",
      "governance",
      "settings",
      "appointments",
      "agent",
    ]) {
      await go(page);
      await snap(page);
      if (page === "knowledge") {
        await click("Compare policies 205, 206 and 212");
        await snap("conflict");
        await p.keyboard.press("Escape");
      }
    }
  }
  await go("assistant");
  await click("New conversation");
  await wait(700);
  async function chat(q) {
    await p.getByLabel("Ask MissDesk").fill(q);
    const response = p.waitForResponse((r) => r.url().endsWith("/chat"), {
      timeout: 120000,
    });
    await click("Send");
    const res = await response;
    const data = await res.json();
    console.log(
      res.status(),
      data.reply?.slice(0, 140),
      data.citations?.length,
      data.offers?.length,
      data.detail,
    );
    await wait(800);
    return data;
  }
  const answer = await chat(
    "Can I take a graduate course without joining a degree program?",
  );
  await snap("chat");
  if (answer.citations?.length) {
    await p.locator(".cite").first().click();
    await snap("evidence");
    await audit();
    assert.match(
      await p.locator("dialog a").first().getAttribute("href"),
      /^https:/,
    );
    await p.keyboard.press("Escape");
  }
  const pdf = await p.request.get(
    await p
      .getByText("Download PDF", { exact: true })
      .getAttribute("href")
      .then((h) => origin + h),
  );
  assert.equal((await pdf.body()).subarray(0, 4).toString(), "%PDF");
  await click("Email transcript");
  await click("Approve action");
  await p.getByText(/Simulated PDF/).waitFor({ timeout: 6000 });
  await click("Dismiss");
  await go("agent");
  await snap("trace");
  await click("Next");
  await p.locator(".trace .note").scrollIntoViewIfNeeded();
  await snap("inspector");
  await click("New conversation");
  await wait(700);
  const proposal = await chat("Book me Monday at 9 AM");
  await snap("proposal");
  await click("Review appointment");
  await snap("approval");
  assert.equal(
    (
      await (
        await p.request.get(origin + "/api/appointments?student=Chandu")
      ).json()
    ).appointments.length,
    0,
  );
  await click("Approve action");
  await wait(1200);
  await go("appointments");
  await snap("confirmed");
  const original = (
    await (
      await p.request.get(origin + "/api/appointments?student=Chandu")
    ).json()
  ).appointments[0];
  assert.equal(original.status, "confirmed");
  assert.equal((await p.request.get(origin + original.ics_url)).status(), 200);
  await click("Reschedule");
  await p.locator(".grid button").last().click();
  await click("Approve action");
  await wait(1200);
  await snap("moved");
  assert.notEqual(
    (
      await (
        await p.request.get(origin + "/api/appointments?student=Chandu")
      ).json()
    ).appointments[0].slot,
    original.slot,
  );
  await click("Cancel appointment");
  await click("Approve action");
  await wait(1200);
  assert.equal(await btn("Cancel appointment").count(), 0);
  await snap("cancelled");
  await click("Dismiss");
  assert(answer.citations.length);
  assert.equal(
    (
      await p.request.get(
        origin +
          "/api/conversations/" +
          answer.conversation_id +
          "/messages?student=Maya",
      )
    ).status(),
    403,
  );
  await go("evaluation");
  await p.locator(".series").scrollIntoViewIfNeeded();
  await snap("latency");
  assert.equal(errors.length, 0);
} finally {
  console.log(errors);
  await b.close();
}
