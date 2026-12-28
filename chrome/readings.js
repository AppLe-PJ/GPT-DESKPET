// Parse only text from a small usage panel. Never send the panel text to the host.
globalThis.AstraUsage = (() => {
  const labels = /目前用量|當前用量|当前用量|目前使用量|每[週周]上限|每[週周]限[制額额]|本[週周]用量|5\s*小[時时](?:用量)?(?:上限|限制)|current usage|weekly limit|5[- ]hour (?:usage )?limit/gi;
  const normalize = value => value.normalize("NFKC").replace(/\s+/g, " ").trim();

  function remaining(text) {
    const prefix = /(已使用|已用|剩[餘余]|還剩|还剩|used|remaining|left)\s*:?\s*(\d{1,3}(?:\.\d+)?)\s*%/i;
    const suffix = /(?:^|[^\d.])(\d{1,3}(?:\.\d+)?)\s*%\s*(used|remaining|left|已使用|已用|剩[餘余])/i;
    const pre = text.match(prefix);
    const post = text.match(suffix);
    if (!pre && !post) return null;
    const value = Number(pre ? pre[2] : post[1]);
    if (value > 100) return null;
    const used = /已用|已使用|used/i.test(pre ? pre[1] : post[2]);
    return Math.round((used ? 100 - value : value) * 100) / 100;
  }

  function resetTime(text, now) {
    const match = text.match(/(?:重[設置设](?:時間|时间)?|resets?(?: at| on)?)\s*:?\s*(?:於|于)?\s*(?:(\d{1,2})\s*[月/]\s*(\d{1,2})\s*日?)?\s*(上午|下午|早上|晚上|中午)?\s*(\d{1,2}):(\d{2})\s*(AM|PM)?/i);
    if (!match) return 0;
    const [, m, d, period, hh, mm, suffix] = match;
    let h = Number(hh);
    if (+mm >= 60 || h > 23) return 0;
    if (period || suffix) {
      if (h < 1 || h > 12) return 0;
      h = h % 12 + (/下午|晚上|中午|pm/i.test(period || suffix) ? 12 : 0);
    }
    const result = new Date(now);
    if (m) {
      const year = now.getFullYear() + (now.getMonth() === 11 && +m === 1 ? 1 : 0);
      result.setFullYear(year, +m - 1, +d);
      if (result.getMonth() !== +m - 1 || result.getDate() !== +d) return 0;
    }
    result.setHours(h, +mm, 0, 0);
    // A time without a date means today or the next occurrence after midnight.
    if (!m && result < now && now - result > 60000) result.setDate(result.getDate() + 1);
    return Math.floor(result.getTime() / 1000);
  }

  function parsePanel(raw, product, now = new Date()) {
    const text = normalize(raw);
    if (text.length > 1800) return null;
    const matches = Array.from(text.matchAll(labels));
    const rows = [];
    for (const [i, match] of matches.entries()) {
      const kind = /週|周|week/i.test(match[0]) ? "weekly" : /^5/.test(match[0]) ? "fiveHour" : "current";
      const segment = text.slice(match.index + match[0].length, matches[i + 1]?.index);
      const amount = remaining(segment);
      if (amount == null || rows.some(row => row.kind === kind)) continue;
      const reset = resetTime(segment, now);
      rows.push({kind, remaining: amount, reset});
    }
    if (!rows.length) return null;
    const plans = ["Plus", "Pro", "Ultra", "Business", "Enterprise", "Team", "Free", "Go"];
    const header = text.slice(0, matches[0].index);
    const plan = plans.find(name => new RegExp("\\b" + name + "\\b", "i").test(header)) || "";
    const credits = text.match(/(?:點數|点数|credits)\s*:?\s*([\d,]+(?:\.\d+)?)/i);
    const points = product === "gemini" ? "" : credits?.[1].replaceAll(",", "") || "";
    return {product, plan, rows, points};
  }
  return {parsePanel};
})();
