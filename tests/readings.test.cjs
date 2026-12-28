const test = require("node:test");
const assert = require("node:assert/strict");
require("../chrome/readings.js");

const now = new Date(2026, 11, 28, 14, 30);
const stamp = (...args) => new Date(...args).getTime() / 1000;
const parse = text => AstraUsage.parsePanel(text, "gemini", now);

test("Gemini Pro current and weekly usage, resets and upsell", () => {
  const panel = parse("用量限制 PRO 剛才更新 目前用量 已使用 0% 重設時間：下午5:02 " +
      "每週上限 重設時間：12月30日上午5:02 已使用 37% 訂閱 AI Ultra 即享 5 倍用量");
  assert.equal(panel.plan, "Pro");
  assert.deepEqual(panel.rows, [
    {kind:"current", remaining:100, reset:stamp(2026,11,28,17,2)},
    {kind:"weekly", remaining:63, reset:stamp(2026,11,30,5,2)}
  ]);
});

test("Codex percentages are already remaining, credits are separate", () => {
  const panel = AstraUsage.parsePanel("使用額度來源：你的 Pro 方案 每週上限 剩餘 80% 點數 123 點數 管理用量","codex",now);
  assert.equal(panel.points, "123");
  assert.equal(panel.rows[0].remaining, 80);
});

test("Local time, midnight, new year and fractional percentages", () => {
  const panel = parse("目前用量 已使用 70.5％ 重設時間：上午12:10 每週上限 剩餘 0% 重設時間：1月2日下午12:21");
  assert.deepEqual(panel.rows, [
    {kind:"current", remaining:29.5, reset:stamp(2026,11,29,0,10)},
    {kind:"weekly", remaining:0, reset:stamp(2027,0,2,12,21)}
  ]);
});

test("Ignore ambiguous percentages, invalid values and missing counters", () => {
  for (const text of ["享有 85% 折扣", "目前用量 70%", "每週上限 已使用 140%", "目前用量 已使用 -30%"]) {
    assert.equal(parse(text), null);
  }
  assert.equal(parse("Current usage 10% used").rows[0].remaining, 90);
  assert.equal(parse("Weekly limit 45% remaining").rows[0].remaining, 45);
});
