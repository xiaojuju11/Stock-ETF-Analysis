const $ = (s) => document.querySelector(s);
const colors = ["#185FD5", "#009888", "#e08518", "#8b56cf", "#879ab4"];
const titles = {
  overview: "行业对比",
  records: "行情明细",
  models: "波动预测",
  portfolio: "组合回测",
  lookup: "代码快查",
  jobs: "数据中心",
};
const AUDIT_ACTIONS = [
  "",
  "初始化管理员",
  "登录",
  "退出登录",
  "修改密码",
  "创建用户",
  "变更权限",
  "数据采集",
  "注册模型",
  "切换模型状态",
  "新增研究行业",
  "删除研究行业",
  "手动备份",
  "定时备份",
  "恢复备份",
  "更新偏好",
];
const esc = (x) =>
  String(x ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
const n = (x, p = 2) => {
  if (x == null || x === "") return "—";
  const num = Number(x);
  if (!Number.isFinite(num)) return "—";
  return num.toLocaleString("en-US", {
    minimumFractionDigits: p,
    maximumFractionDigits: p,
  });
};
const pct = (x) => {
  const s = n(x);
  return s === "—" ? "—" : s + "%";
};
const signed = (x) => {
  const s = pct(x);
  if (s === "—") return "—";
  const num = Number(x);
  return `<span class="${num > 0 ? "up" : num < 0 ? "down" : ""}">${num > 0 ? "+" : ""}${s}</span>`;
};
const icon =
  '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M12 2v13m-6-6 6 6 6-6M3 15v6h18v-6"/></svg>';
const tag = (s, c = "") => `<span class="tag ${c}">${esc(s)}</span>`;
const roleLabel = (role) => (role === "admin" ? "管理员" : role === "system" ? "系统" : "普通用户");
const table = (head, rows) =>
  `<div class="scroll"><table><thead><tr>${head.map((h) => "<th>" + h + "</th>").join("")}</tr></thead><tbody>${rows.map((r) => "<tr>" + r.map((c) => "<td>" + c + "</td>").join("") + "</tr>").join("")}</tbody></table></div>`;
const boxes = (arr) =>
  '<div class="tiles">' +
  arr
    .map(
      ([k, v]) =>
        `<div class="panel"><p class="sub">${k}</p><div class="value">${v}</div></div>`,
    )
    .join("") +
  "</div>";
function options(items, chosen) {
  return items
    .map(
      ([k, label]) =>
        `<option value="${esc(k)}" ${k == chosen ? "selected" : ""}>${esc(label)}</option>`,
    )
    .join("");
}
function segments(items, key, current, style = "") {
  return `<div class="segments ${esc(style)}">${items.map(([k, label]) => `<button type="button" data-${key}="${esc(k)}" class="${current == k ? "on" : ""}" aria-pressed="${current == k}">${esc(label)}</button>`).join("")}</div>`;
}

let currentUser = null,
  needSetup = false,
  state,
  v,
  sector = "银行",
  start = "",
  end = "",
  run = 0,
  metric = "nav",
  period = "day",
  range = "1Y",
  showMA = false,
  page = 1,
  filter = "",
  symbol = "",
  model = "",
  sortAsc = false,
  requestId = 0,
  timer,
  toastTimer,
  settingsLoaded = false,
  backups = [],
  dictData = null,
  usersList = [],
  auditLogs = [],
  auditFilter = "",
  secStatus = null,
  watchlistData = null,
  compareResult = null,
  compareBefore = 0,
  compareAfter = 0,
  dictQuery = "",
  newModelAlgo = "极端随机树",
  newModelTrees = 64,
  groupsList = [],
  lookupCode = "600519",
  lookupCompare = "000300",
  lookupDays = 365,
  lookupResult = null,
  lookupLoading = false,
  lookupError = "",
  threshold = 30;
const watch = new Set();

const isAdmin = () => currentUser?.role === "admin";
const storageKey = (field) => (currentUser ? `${field}:${currentUser.id}` : field);

function resetSessionData() {
  clearTimeout(timer);
  requestId++;
  state = null;
  v = null;
  run = 0;
  start = "";
  end = "";
  filter = "";
  symbol = "";
  model = "";
  settingsLoaded = false;
  backups = [];
  dictData = null;
  usersList = [];
  auditLogs = [];
  auditFilter = "";
  secStatus = null;
  watchlistData = null;
  compareResult = null;
  compareBefore = 0;
  compareAfter = 0;
  groupsList = [];
  lookupResult = null;
  lookupError = "";
  watch.clear();
  threshold = 30;
}

function loadLocalPrefs() {
  watch.clear();
  try {
    const saved = JSON.parse(localStorage.getItem(storageKey("watch")) || "[]");
    if (Array.isArray(saved)) saved.forEach((c) => watch.add(c));
  } catch {
    // ignore malformed localStorage
  }
  const savedTh = Number(localStorage.getItem(storageKey("threshold")));
  threshold = Number.isFinite(savedTh) && savedTh >= 1 && savedTh <= 300 ? savedTh : 30;
}

function persistLocalPrefs() {
  if (!currentUser) return;
  try {
    localStorage.setItem(storageKey("watch"), JSON.stringify([...watch]));
    localStorage.setItem(storageKey("threshold"), String(threshold));
  } catch {
    // ignore quota errors
  }
}

async function syncSettings() {
  if (settingsLoaded || !currentUser) return;
  settingsLoaded = true;
  loadLocalPrefs();
  try {
    const s = await api("settings");
    if (Array.isArray(s.watch)) {
      watch.clear();
      s.watch.forEach((c) => watch.add(c));
    }
    if (typeof s.threshold === "number" && Number.isFinite(s.threshold) && s.threshold >= 1) {
      threshold = s.threshold;
    }
    persistLocalPrefs();
  } catch {
    // Fallback to user-scoped localStorage
  }
}

async function saveSettings() {
  persistLocalPrefs();
  watchlistData = null;
  try {
    await api("settings", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ watch: [...watch], threshold }),
    });
  } catch (err) {
    toast(err.message);
  }
}

const route = () =>
  Object.hasOwn(titles, location.hash.slice(1))
    ? location.hash.slice(1)
    : "overview";

function toast(msg) {
  const t = $("#toast");
  t.hidden = false;
  t.textContent = msg;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => (t.hidden = true), 3800);
}

function renderHeaderChrome() {
  const loggedIn = Boolean(currentUser);
  $("#mainNav").hidden = !loggedIn;
  $("#status").hidden = !loggedIn;
  const menu = $("#userMenu");
  menu.hidden = !loggedIn;
  if (!loggedIn) {
    menu.innerHTML = "";
    return;
  }
  menu.innerHTML = `<span class="user-chip">${esc(currentUser.username)}<span class="role-badge ${isAdmin() ? "admin" : ""}">${esc(roleLabel(currentUser.role))}</span></span><button type="button" class="ghost-btn" data-action="change-password">改密</button><button type="button" class="ghost-btn" data-action="logout">退出</button>`;
}

function showAuthGate(setupMode, message = "") {
  needSetup = Boolean(setupMode);
  currentUser = null;
  resetSessionData();
  renderHeaderChrome();
  $("#toolbar").innerHTML = "";
  $("#notice").innerHTML = "";
  $("#content").hidden = true;
  const gate = $("#authGate");
  gate.hidden = false;
  gate.innerHTML = `<div class="auth-wrap"><div class="auth-card">
    <div class="auth-brand"><img width="38" height="38" src="/mark.svg" alt="" /><div><h1>同行研析</h1><p>${needSetup ? "首次启动 · 创建管理员账号" : "请登录后访问股票与 ETF 分析系统"}</p></div></div>
    ${message ? `<p class="auth-error" id="authError">${esc(message)}</p>` : '<p class="auth-error" id="authError" hidden></p>'}
    <form class="auth-form" id="authForm">
      <label>用户名<input type="text" id="authUsername" name="username" required minlength="2" maxlength="32" pattern="[\\w.-]{2,32}" autocomplete="username" placeholder="2–32 位字母、数字、点或下划线" /></label>
      <label>密码<input type="password" id="authPassword" name="password" required minlength="8" maxlength="128" autocomplete="${needSetup ? "new-password" : "current-password"}" placeholder="至少 8 位" /></label>
      ${needSetup ? '<label>确认密码<input type="password" id="authConfirm" name="confirm" required minlength="8" maxlength="128" autocomplete="new-password" placeholder="再次输入管理员密码" /></label>' : ""}
      <button type="submit" class="primary" id="authSubmit">${needSetup ? "创建管理员并进入系统" : "登录"}</button>
    </form>
    <p class="note">${needSetup ? "首个账号将自动设为管理员，具备数据采集、模型注册与启停、备份恢复、用户管理与审计查看权限。" : "普通用户可查看分析、导出报表、维护个人自选与预警阈值；管理操作需管理员角色。"}</p>
    <div class="auth-badges">${tag("HTTPS TLS 传输", "good")}${tag("Argon2id 口令哈希")}${tag("Fernet 字段加密")}</div>
  </div></div>`;
  $("#authForm").onsubmit = async (e) => {
    e.preventDefault();
    const errEl = $("#authError");
    const submitBtn = $("#authSubmit");
    const username = $("#authUsername").value.trim();
    const password = $("#authPassword").value;
    if (needSetup && password !== $("#authConfirm").value) {
      errEl.hidden = false;
      errEl.textContent = "两次输入的密码不一致";
      return;
    }
    errEl.hidden = true;
    submitBtn.disabled = true;
    try {
      const wasSetup = needSetup;
      const user = await api(wasSetup ? "setup" : "login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username, password }),
        skipAuthRedirect: true,
      });
      currentUser = user;
      needSetup = false;
      gate.hidden = true;
      gate.innerHTML = "";
      $("#content").hidden = false;
      renderHeaderChrome();
      loadLocalPrefs();
      toast(wasSetup ? "管理员初始化完成" : `欢迎回来，${user.username}`);
      load();
    } catch (err) {
      errEl.hidden = false;
      errEl.textContent = err.message;
    } finally {
      submitBtn.disabled = false;
    }
  };
}

async function api(url, opts = {}) {
  const { skipAuthRedirect, ...fetchOpts } = opts;
  const r = await fetch("/api/" + url, fetchOpts);
  const json = await r.json().catch(() => null);
  if (!r.ok) {
    if (r.status === 401 && !skipAuthRedirect) {
      showAuthGate(false, typeof json?.detail === "string" ? json.detail : "登录已过期，请重新登录");
    }
    throw Error(
      typeof json?.detail == "string"
        ? json.detail
        : `请求失败（HTTP ${r.status}），请检查日期与筛选条件`,
    );
  }
  return json;
}

function chooseRange(r) {
  range = r;
  const q = (v?.info.id == run ? v.info : state.current).quality;
  end = q.last;
  let date = new Date(end + "T00:00:00Z");
  const day = date.getUTCDate();
  date.setUTCDate(1);
  date.setUTCMonth(
    date.getUTCMonth() - ({ "3M": 3, "6M": 6, "1Y": 12, "3Y": 36 }[r] || 0),
  );
  date.setUTCDate(
    Math.min(
      day,
      new Date(
        Date.UTC(date.getUTCFullYear(), date.getUTCMonth() + 1, 0),
      ).getUTCDate(),
    ),
  );
  start =
    r == "all"
      ? q.first
      : [date.toISOString().slice(0, 10), q.first].sort().pop();
}

const currentFilter = () => {
  const params = {
    sector,
    run,
    code: filter.length == 6 ? filter : "",
    kind: filter.length == 6 ? "" : filter,
  };
  if (start) params.start = start;
  if (end) params.end = end;
  return params;
};

function toolbar() {
  const r = route(),
    jobs = r == "jobs",
    isLookup = r == "lookup",
    q = state.current?.quality;
  document
    .querySelectorAll("nav a")
    .forEach((a) => a.classList.toggle("active", a.hash == "#" + r));
  const status = $("#status"),
    job = state.jobs[0];
  status.className =
    "status" +
    (job?.status == "失败" || state.current?.mode == "demo" ? " warning" : "");
  status.textContent =
    job?.status == "运行中"
      ? "采集运行中"
      : job?.status == "失败"
        ? "采集失败 · 查看日志"
        : state.current
          ? (state.current.mode == "market" ? "行情截至 " : "模拟数据 ") +
            q.last
          : "尚无快照";
  const c = v?.comparison;
  const description = jobs
    ? "采集进度、行业池管理、备份恢复、权限与安全"
    : isLookup
      ? "输入任意 6 位 A 股或 ETF 代码即时对比（优先读取本地快照，否则在线抓取）"
      : c
        ? `${esc(sector)}行业　 /　 ${esc(c.days[0])} 至 ${esc(c.days.at(-1))}　 /　 ${c.common} 个共同交易日`
        : "股票与行业 ETF 风险收益对比";
  const url = "/api/view?" + new URLSearchParams(currentFilter());
  $("#toolbar").innerHTML =
    `<div class="heading"><div><h1>${titles[r]}</h1><p>${description}</p></div>${!jobs && !isLookup && v ? `<div class="cluster"><a class="btn" href="${url}&export=csv">${icon} 导出 CSV</a><a class="btn" href="${url}&export=xlsx">${icon} 导出 Excel</a><a class="btn primary" href="${url}&export=docx">${icon} 导出分析报告</a></div>` : ""}</div>` +
    (jobs || isLookup || !q
      ? ""
      : `<div class="controls">${segments(
          state.sectors.map((k) => [k, k]),
          "sector",
          sector,
          "sectors",
        )}
 <form class="opts" id="dateForm">${segments(
   [
     ["3M", "近3月"],
     ["6M", "半年"],
     ["1Y", "1年"],
     ["3Y", "3年"],
     ["all", "全部"],
   ],
   "range",
   range,
 )}
 <input aria-label="开始日期" required type="date" id="start" value="${esc(start)}"> 至 <input aria-label="结束日期" required type="date" id="end" value="${esc(end)}"><button type="submit">应用</button></form></div>`);
  $("#dateForm")?.addEventListener("submit", (e) => {
    e.preventDefault();
    start = $("#start").value;
    end = $("#end").value;
    range = "";
    load();
  });
  const warning = [];
  if (v && v.info.quality.last === end && c.days.at(-1) !== end)
    warning.push("期末价格不全，对齐至 " + c.days.at(-1));
  if (v?.info.mode == "demo") warning.push("模拟快照，仅供功能演示");
  if (job?.status == "失败")
    warning.push("最近一次采集失败，正在使用已保存的数据");
  if (v && v.info.id !== state.current?.id)
    warning.push("正在浏览历史快照 #" + v.info.id);
  if (
    v &&
    v.info.mode == "market" &&
    Date.now() - Date.parse(v.info.quality.last) > 5 * 86400000
  )
    warning.push("行情已有超过 5 天未更新");
  $("#notice").innerHTML =
    warning.length && !jobs && !isLookup
      ? `<div class="warnbox">${warning.map(esc).join("。")} <a href="#jobs">查看数据中心 →</a></div>`
      : "";
}

function plot(id, lines, ylabel, extra = {}) {
  const layout = {
    autosize: true,
    paper_bgcolor: "transparent",
    plot_bgcolor: "transparent",
    margin: { t: 10, r: 18, b: 38, l: 49 },
    hovermode: "x unified",
    font: {
      family: "Segoe UI, Microsoft YaHei, sans-serif",
      size: 11,
      color: "#677c96",
    },
    xaxis: {
      type: "date",
      tickformat:
        lines[0]?.x?.length &&
        Date.parse(lines[0].x.at(-1)) - Date.parse(lines[0].x[0]) <
          190 * 86400000
          ? "%m/%d"
          : "%y/%m",
      hoverformat: "%Y-%m-%d",
      showgrid: false,
      nticks: innerWidth < 620 ? 4 : 8,
      fixedrange: true,
    },
    yaxis: {
      ticksuffix: ylabel,
      gridcolor: "#e5edf5",
      zerolinecolor: "#b4c5d6",
      fixedrange: true,
    },
    showlegend: false,
    hoverlabel: { bgcolor: "white", font: { size: 12, color: "#193754" } },
    ...extra,
  };
  Plotly.newPlot(id, lines, layout, {
    displayModeBar: false,
    responsive: true,
    locale: "zh-CN",
  });
}

function line(name, x, y, color, i = 0) {
  return {
    name,
    x,
    y,
    mode: "lines",
    line: { color, width: i === 0 ? 2.6 : 1.75 },
    connectgaps: false,
    hovertemplate: "%{y:.2f}<extra>" + name + "</extra>",
  };
}

function legend(lines, id) {
  return `<div class="legend">${lines.map((s, i) => `<button data-toggle="${i}" data-id="${esc(id)}" title="显示或隐藏曲线"><i class="line" style="--c:${s.line.color}"></i>${esc(s.name)}</button>`).join("")}</div>`;
}

function spark(y, col) {
  if (!Array.isArray(y) || y.length < 2)
    return '<svg class="spark" viewBox="0 0 96 25"></svg>';
  const vals = y.filter((x) => x != null && Number.isFinite(Number(x)));
  if (vals.length < 2) return '<svg class="spark" viewBox="0 0 96 25"></svg>';
  const lo = Math.min(...vals),
    hi = Math.max(...vals),
    denom = Math.max(y.length - 1, 1);
  return `<svg class="spark" viewBox="0 0 96 25"><path d="${y.map((z, i) => (z == null || !Number.isFinite(Number(z)) ? "" : (i == 0 || y[i - 1] == null || !Number.isFinite(Number(y[i - 1])) ? "M" : "L") + ((i * 95) / denom).toFixed(2) + " " + (23 - (21 * (z - lo)) / (hi - lo || 1)).toFixed(1))).join(" ")}" fill="none" stroke="${col}" stroke-width="1.5"/></svg>`;
}

function star(code) {
  return `<button type="button" data-star="${esc(code)}" class="star ${watch.has(code) ? "saved" : ""}" aria-label="切换自选 ${esc(code)}">${watch.has(code) ? "★" : "☆"}</button>`;
}

function marketContext() {
  const x = v.cross;
  const rows = x?.rows || [],
    count = rows.filter((r) => r.delta > 0).length;
  return `<article class="panel"><h2>五行业同区间比较</h2>${
    !x
      ? '<p class="note">全体共同交易日不足，请扩大日期范围。</p>'
      : `
 <p class="sub">${esc(x.first)} 至 ${esc(x.last)}，20 只标的同时有价格的首尾日期，${x.observations} 组共同有效日收益。</p>
 ${table(
   [
     "行业",
     "三股收益中位数",
     "ETF 收益",
     "收益差（百分点）",
     "三股波动率中位数",
     "ETF 波动率",
   ],
   rows.map((r) => [
     `<button class="link" data-sector="${esc(r.sector)}">${esc(r.sector)}</button>`,
     signed(r.stock),
     signed(r.etf),
     n(r.delta),
     pct(r.stock_vol),
     pct(r.etf_vol),
   ]),
 )}
 <p class="callout">有 ${count} 个行业的个股收益中位数高于对应 ETF。中位数描述样本分布，等权投资结果可在<a class="link" href="#portfolio">组合回测</a>中查看。</p>`
  }</article>
 <article class="panel"><h2>行业 ETF 月度季节性</h2>
 <p class="sub">全快照按月末收盘价计算月收益，剔除首尾月份，按日历月取均值。红色表示上涨，绿色表示下跌，悬停查看样本量。</p>
 <div id="season" class="chart"></div><p class="note">单月仅有数年观测，色块反映样本期的历史差异，不代表稳定规律。</p></article>`;
}

function overview() {
  const c = v.comparison,
    ms = c.metrics,
    rank = [...ms].sort((a, b) => b.gain - a.gain);
  const min = Math.min(...ms.map((m) => m.gain), 0),
    max = Math.max(...ms.map((m) => m.gain), 0),
    unit = 100 / (max - min || 1);
  const trend = period != "day" && metric == "nav" ? c[period] : null;
  let lines = ms.map((m, i) =>
    line(
      m.name,
      trend ? trend.map((r) => r.day) : c.days,
      trend ? trend.map((r) => r[m.code]) : c[metric][m.code],
      colors[i],
      i,
    ),
  );
  if (metric == "nav") {
    if (showMA && period == "day" && c.ma) {
      const ma7 = line("ETF MA7", c.days, c.ma.ma7, "#0c8599", 5);
      ma7.line.dash = "dash";
      ma7.line.width = 1.5;
      const ma30 = line("ETF MA30", c.days, c.ma.ma30, "#c2255c", 6);
      ma30.line.dash = "dashdot";
      ma30.line.width = 1.5;
      lines.push(ma7, ma30);
    }
    const lookup = new Map(c.days.map((d, i) => [d, c.benchmark[i]]));
    const base = line(
      "沪深300",
      lines[0].x,
      lines[0].x.map((day) => lookup.get(day)),
      colors[4],
      4,
    );
    base.line.dash = "dot";
    lines.push(base);
  }
  const label = { nav: "累计表现", vol: "30 日滚动波动率", draw: "历史回撤" }[
    metric
  ];
  $("#content").innerHTML = `<div class="grid"><article class="panel">
 <div class="spread"><h2>${label} <small>${metric == "nav" ? "　起点 = 100" : "　单位 %"}</small></h2>
 ${segments(
   [
     ["nav", "收益"],
     ["vol", "波动率"],
     ["draw", "回撤"],
   ],
   "metric",
   metric,
 )}</div>
 ${legend(lines, "mainPlot")}<div class="chart" id="mainPlot" aria-label="${label}走势图"></div>
 <div class="spread"><small>${metric == "nav" ? "后复权收盘价归一化，虚线为市场参照" : metric == "vol" ? "基于连续历史 30 个交易日日收益计算，缺口处不填零" : "按区间内历次高点计算，数值越大回撤越深"}</small>${
   metric == "nav"
     ? `<div class="cluster">${
         period == "day" && c.ma
           ? `<button type="button" class="subbtn ${showMA ? "on" : ""}" data-action="toggle-ma" aria-pressed="${showMA}">ETF 均线</button>`
           : ""
       }${segments(
         [
           ["day", "日"],
           ["week", "周"],
           ["month", "月"],
         ],
         "period",
         period,
       )}</div>`
     : ""
 }</div>
 </article><article class="panel"><div class="spread"><h2>区间收益排名</h2>${tag(sector + " / 4 只")}</div>
 <div class="spec">${rank.map((m) => `<div class="rank"><span><i class="dot" style="--c:${colors[ms.indexOf(m)]}"></i>${esc(m.name)}　<small>${esc(m.code)}</small></span><b class="num">${signed(m.gain)}</b><div class="track"><i style="--c:${colors[ms.indexOf(m)]};left:${(Math.min(m.gain, 0) - min) * unit}%;width:${Math.abs(m.gain) * unit}%"></i></div></div>`).join("")}</div>
 <p class="callout">${esc(v.findings[0] || "")}</p><p class="note">${esc(v.findings[1] || "")}</p></article></div>
 <article class="panel"><div class="spread"><h2>风险收益对照</h2><a class="link" href="#records">查看逐日行情 →</a></div>
 ${table(
   [
     "标的 / 代码",
     "区间走势",
     "收盘价（元）",
     "区间收益",
     "相对 ETF（百分点）",
     "月环比",
     "年同比",
     "年化波动率",
     "最大回撤",
     "缺失日",
   ],
   ms.map((m, i) => [
     `<div class="name">${star(m.code)}<i class="dot" style="--c:${colors[i]}"></i>${esc(m.name)}<small>${esc(m.code)}</small></div>`,
     spark(c.nav[m.code], colors[i]),
     n(m.last, i ? 2 : 3),
     signed(m.gain),
     i ? (m.spread > 0 ? "+" : "") + n(m.spread) : "基准",
     signed(m.mom),
     signed(m.yoy),
     pct(m.vol),
     pct(m.draw),
     m.missing,
   ]),
 )}
 <p class="note">${esc(v.meta[0].name)}跟踪${esc(v.meta[0].track)}。以 ${c.pairs} 组共同有效日收益估算波动率，回撤按正数记录。缺失交易日不填补。星标可加入自选。</p></article>
 <div class="grid split"><article class="panel"><h2>风险与收益分布</h2><div class="chart" id="scatter"></div></article><article class="panel"><h2>年度收益对比</h2><p class="sub">全快照各年首尾收盘价，末年截至最新可用交易日</p><div class="chart" id="annual"></div></article></div>${marketContext()}`;
  const names = v.seasons.map((r) => r.sector);
  Plotly.newPlot(
    "season",
    [
      {
        type: "heatmap",
        z: v.seasons.map((r) => r.means),
        y: names,
        x: Array.from({ length: 12 }, (_, i) => i + 1 + "月"),
        colorscale: [
          [0, "#007b70"],
          [0.5, "#f4f7fc"],
          [1, "#cb454e"],
        ],
        zmid: 0,
        xgap: 2,
        ygap: 2,
        showscale: false,
        customdata: v.seasons.map((r) => r.counts),
        hovertemplate:
          "%{y} · %{x} 平均收益 %{z:.2f}%<br>样本数 %{customdata}<extra></extra>",
        texttemplate: innerWidth >= 850 ? "%{z:.1f}%" : "",
      },
    ],
    {
      margin: { l: 52, r: 6, b: 43, t: 10 },
      xaxis: { fixedrange: true },
      yaxis: { fixedrange: true },
      font: { size: 12, color: "#35516a" },
    },
    { displayModeBar: false, responsive: true },
  );

  plot("mainPlot", lines, metric == "nav" ? "" : "%");
  plot(
    "scatter",
    ms.map((m, i) => ({
      name: m.name,
      x: [m.vol],
      y: [m.gain],
      mode: "markers",
      marker: { size: 15, color: colors[i] },
    })),
    "%",
    {
      showlegend: true,
      legend: { orientation: "h", y: -0.28 },
      xaxis: { title: { text: "年化波动率 (%)" }, fixedrange: true },
      yaxis: { title: { text: "区间收益 (%)" }, fixedrange: true },
      margin: { l: 56, b: 70, r: 20, t: 10 },
      hovermode: "closest",
    },
  );
  const bars = ms.map((m, i) => {
    const a = v.annual.filter((x) => x.year != "全部" && x.code == m.code);
    return {
      type: "bar",
      x: a.map((x) => x.year),
      y: a.map((x) => x.gain * 100),
      name: m.name,
      marker: { color: colors[i] },
    };
  });
  plot("annual", bars, "%", {
    showlegend: true,
    legend: { orientation: "h", y: -0.18 },
    xaxis: { type: "category", fixedrange: true },
  });
}

function records() {
  const pageSize = 20,
    pages = Math.max(Math.ceil(v.records.length / pageSize), 1);
  const list = v.records.map((r, i) => [r, i]);
  if (sortAsc) list.reverse();
  const rows = list.slice((page - 1) * pageSize, page * pageSize);
  $("#content").innerHTML =
    `<article class="panel"><div class="spread"><div><h2>日线记录　${tag(v.records.length + " 条")}</h2><p class="sub">明细筛选同步到 CSV 与 Excel，行业比较仍保留组内四只标的。</p></div>
 <div class="cluster"><select id="filter" aria-label="标的筛选">${options([["", "全部标的"], ["股票", "所有个股"], ["ETF", "行业 ETF"], ...v.meta.map((m) => [m.code, m.name])], filter)}</select><button data-action="sort">${sortAsc ? "日期升序 ↑" : "日期降序 ↓"}</button></div></div>
 ${table(
   [
     "交易日",
     "标的",
     "代码",
     "收盘价",
     "后复权收盘",
     "成交量（股或份）",
     "日收益率",
     "质量标记",
     "操作",
   ],
   rows.map(([r, i]) => [
     esc(r.day),
     esc(r.name),
     esc(r.code),
     n(r.price, 3),
     n(r.adj, 3),
     n(r.volume, 0),
     signed(r.ret == null ? null : r.ret * 100),
     tag(r.flag, r.flag == "正常" ? "good" : "warn"),
     `<button class="link" data-row="${i}">详情 →</button>`,
   ]),
 )}
 <div class="cluster pages"><button data-page="${page - 1}" ${page === 1 ? "disabled" : ""}>上一页</button>第 ${page} / ${pages} 页<button data-page="${page + 1}" ${page >= pages ? "disabled" : ""}>下一页</button></div></article>`;
}

function detail(r) {
  const d = $("#detail");
  d.innerHTML =
    `<div class="spread"><h2>${esc(r.name)}　${esc(r.code)}</h2><button data-action="close">关闭</button></div>` +
    [
      ["交易日", r.day],
      ["收盘价（元）", n(r.price, 3)],
      ["后复权价", n(r.adj, 3)],
      ["成交量（股或份）", n(r.volume, 0)],
      ["日收益率", r.ret == null ? "—" : pct(100 * r.ret)],
      ["7 日年化波动", r.vol7 == null ? "—" : pct(100 * r.vol7)],
      ["30 日年化波动", r.vol30 == null ? "—" : pct(100 * r.vol30)],
      ["标记", r.flag],
      ["快照", "#" + r.run],
      ["来源", r.source],
      ["采集时间", r.fetched],
    ]
      .map(
        ([k, val]) =>
          `<div class="spread"><small>${k}</small><b>${esc(val)}</b></div>`,
      )
      .join("");
  d.showModal();
}

function openPasswordDialog() {
  const d = $("#detail");
  d.innerHTML = `<div class="spread"><h2>修改登录密码</h2><button type="button" data-action="close">关闭</button></div>
    <p class="sub">修改成功后将刷新当前会话并使其他设备上的登录态失效。</p>
    <p class="auth-error" id="pwError" hidden style="margin-top:10px"></p>
    <form class="dialog-form" id="pwForm">
      <label>当前密码<input type="password" id="pwCurrent" required maxlength="128" autocomplete="current-password" /></label>
      <label>新密码（至少 8 位）<input type="password" id="pwNew" required minlength="8" maxlength="128" autocomplete="new-password" /></label>
      <label>确认新密码<input type="password" id="pwConfirm" required minlength="8" maxlength="128" autocomplete="new-password" /></label>
      <div class="cluster" style="justify-content:flex-end;margin-top:4px"><button type="button" data-action="close">取消</button><button type="submit" class="primary">保存新密码</button></div>
    </form>`;
  d.showModal();
  $("#pwForm").onsubmit = async (e) => {
    e.preventDefault();
    const errEl = $("#pwError");
    const cur = $("#pwCurrent").value;
    const next = $("#pwNew").value;
    if (next !== $("#pwConfirm").value) {
      errEl.hidden = false;
      errEl.textContent = "两次输入的新密码不一致";
      return;
    }
    errEl.hidden = true;
    try {
      currentUser = await api("password", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ current_password: cur, new_password: next }),
        skipAuthRedirect: true,
      });
      d.close();
      renderHeaderChrome();
      toast("密码已更新，其他会话已注销");
    } catch (err) {
      errEl.hidden = false;
      errEl.textContent = err.message;
    }
  };
}

function models() {
  const s = v.info.summary,
    enabled = v.models.slice(1).filter((m) => m.enabled),
    fallbackModel = v.models[1]?.model || v.models[0]?.model || "";
  if (!enabled.some((m) => m.model === model))
    model =
      enabled.find((m) => m.model === s.selected)?.model ||
      enabled[0]?.model ||
      fallbackModel;
  if (!v.meta.some((m) => m.code == symbol)) symbol = v.meta[0].code;
  const rows = v.predictions.filter(
      (r) => r.code == symbol && r.model == model,
    ),
    base = v.predictions.filter(
      (r) => r.code == symbol && r.model == "历史基线",
    );
  const last = rows.at(-1),
    activeModel = v.models.find((m) => m.model == model),
    sample = activeModel?.scores.by_code[symbol],
    importance = activeModel?.scores.importance || [];
  const lines = [
    line(
      "实际波动率",
      rows.map((r) => r.day),
      rows.map((r) => r.actual),
      colors[1],
    ),
    line(
      model,
      rows.map((r) => r.day),
      rows.map((r) => r.prediction),
      colors[0],
      1,
    ),
    line(
      "历史基线",
      base.map((r) => r.day),
      base.map((r) => r.prediction),
      colors[4],
      1,
    ),
  ];
  lines[2].line.dash = "dot";
  const fmtTime = (t) => (t ? String(t).slice(0, 19).replace("T", " ") : "—");
  $("#content").innerHTML =
    `<div class="spread"><h2>未来 5 个交易日的年化波动率</h2><div class="cluster"><select id="symbol" aria-label="预测标的">${options(
      v.meta.map((m) => [m.code, m.name]),
      symbol,
    )}</select><select id="model" aria-label="预测模型">${options(
      enabled.map((m) => [m.model, m.model]),
      model,
    )}</select></div></div>
 ${boxes([
   ["区间末次预测", pct(last?.prediction)],
   ["基准估计", pct(base.at(-1)?.prediction)],
   ["该标的测试 MAE（百分点）", n(sample?.mae)],
   ["该标的测试样本", sample?.n || 0],
 ])}
 <article class="panel"><div class="spread"><h2>预测与实际走势</h2>${tag("快照 #" + v.info.id + " / 已启用 " + enabled.length + " 个模型")}</div>
 ${rows.length ? `${legend(lines, "forecast")}<div class="chart" id="forecast"></div><p class="sub">横轴为预测发起日，目标为之后 5 个交易日日收益的样本标准差 × √252。选中区间按发起日筛选。实际值待观测或缺失时留空。</p>` : `<p class="callout">此区间没有测试预测，测试从 ${esc(s.test_start)} 开始。<button class="link" data-range="all">查看全部</button></p>`}
 </article>
 <article class="panel"><div class="spread"><div><h2>模型评估与版本管理</h2><p class="sub">5 个行业的 20 只研究标的　 /　 测试期 ${esc(s.test_start)} 至 ${esc(s.test_end)}　 /　 误差单位为百分点</p></div>${tag("共 " + v.models.length + " 个版本")}</div>
 ${table(
   [
     "模型 / 版本",
     "树数量",
     "验证 MAE",
     "测试 MAE",
     "测试 RMSE",
     "各标的平均 MAE",
     "样本数",
     "注册时间",
     "状态 / 操作",
   ],
   v.models.map((m, i) => [
     esc(m.model) +
       (s.selected == m.model ? "　" + tag("验证优选") : "") +
       (m.model.includes(" v") ? "　" + tag("注册版本", "good") : ""),
     m.trees == null ? "—" : m.trees,
     n(m.scores.validation.mae),
     n(m.scores.test.mae),
     n(m.scores.test.rmse),
     n(m.scores.macro_mae),
     m.scores.test.n,
     esc(fmtTime(m.created)),
     i === 0
       ? tag("固定基线", "muted")
       : isAdmin()
         ? `<button class="link" data-model="${esc(m.model)}">${m.enabled ? "停用" : "启用"}</button>`
         : tag(m.enabled ? "已启用" : "已停用", m.enabled ? "good" : "muted"),
   ]),
 )}
 <p class="callout">${esc(v.findings.at(-1) || "")}</p>
 <p class="note">训练期 ${esc(s.train_start)} 至 ${esc(s.train_end)}，共 ${s.train_rows} 个样本。验证期 ${esc(s.validation_start)} 至 ${esc(s.validation_end)}。每个区间末尾清除标签跨界的样本。输入为过去 5、10、20 日波动率、当日收益、10 日动量与相对成交量。停用仅影响曲线选择，历史评估保留。</p>
 ${
   isAdmin()
     ? `<div class="section-divider"></div><form class="inline-form" id="registerModelForm">
         <label>算法<select id="newModelAlgo">${options([["极端随机树", "极端随机树"], ["随机森林", "随机森林"], ["梯度提升", "梯度提升"]], newModelAlgo)}</select></label>
         <label>树数量<input id="newModelTrees" type="number" min="8" max="160" required value="${newModelTrees}" /></label>
         <button type="submit" class="primary" id="registerModelBtn">在快照 #${v.info.id} 上新增模型版本</button>
         <button type="button" data-action="train">按 ${s.trees == 48 ? 80 : 48} 棵树重新采集并训练</button>
       </form>`
     : '<p class="readonly-hint">当前为普通用户，可自由切换与对比已启用模型；新增或启停模型版本需管理员权限。</p>'
 }</article>
 <div class="grid split">
   <article class="panel"><div class="spread"><h2>模型误差对比</h2>${tag("MAE 越低越优")}</div><p class="sub">比较当前快照全部已注册模型的验证集与测试集 MAE。</p><div class="chart compact" id="modelCompare"></div></article>
   <article class="panel"><div class="spread"><h2>特征重要性（${esc(model)}）</h2>${tag("归一化权重 %")}</div>
   ${
     importance.length
       ? `<p class="sub">反映 6 个输入特征在当前模型中的相对贡献（树模型取分裂增益权重，岭回归取标准化系数绝对值占比）。</p><div class="chart compact" id="importance"></div>`
       : `<p class="note">该历史快照（schema v${v.info.config?.schema || 1}）未记录特征权重，重新采集后即可查看各模型的特征贡献。</p>`
   }
   </article>
 </div>
 ${
   rows.length
     ? `<article class="panel"><h2>最近 10 次预测</h2>${table(
         ["发起日", "结束日", "模型预测", "实际值", "基准"],
         rows
           .slice(-10)
           .reverse()
           .map((r) => [
             esc(r.day),
             esc(r.target_end || "未到期"),
             pct(r.prediction),
             pct(r.actual),
             pct(base.find((x) => x.day == r.day)?.prediction),
           ]),
       )}</article>`
     : ""
 }`;
  if (rows.length) plot("forecast", lines, "%");
  Plotly.newPlot(
    "modelCompare",
    [
      {
        type: "bar",
        name: "验证 MAE",
        x: v.models.map((m) => m.model),
        y: v.models.map((m) => m.scores.validation.mae),
        marker: { color: "#879ab4" },
      },
      {
        type: "bar",
        name: "测试 MAE",
        x: v.models.map((m) => m.model),
        y: v.models.map((m) => m.scores.test.mae),
        marker: { color: "#185FD5" },
      },
    ],
    {
      barmode: "group",
      margin: { l: 46, r: 14, t: 10, b: 56 },
      paper_bgcolor: "transparent",
      plot_bgcolor: "transparent",
      yaxis: { gridcolor: "#e5edf5", fixedrange: true },
      xaxis: { fixedrange: true, tickangle: v.models.length > 4 ? -20 : 0 },
      legend: { orientation: "h", y: -0.32 },
      font: { family: "Segoe UI, Microsoft YaHei, sans-serif", size: 11, color: "#35516a" },
    },
    { displayModeBar: false, responsive: true },
  );
  if (importance.length) {
    const ordered = [...importance].reverse();
    Plotly.newPlot(
      "importance",
      [
        {
          type: "bar",
          orientation: "h",
          x: ordered.map((item) => item.weight),
          y: ordered.map((item) => item.label),
          text: ordered.map((item) => n(item.weight, 1) + "%"),
          textposition: "outside",
          cliponaxis: false,
          marker: { color: "#185FD5" },
          hovertemplate: "%{y}：%{x:.2f}%<extra></extra>",
        },
      ],
      {
        margin: { l: 90, r: 68, t: 10, b: 30 },
        paper_bgcolor: "transparent",
        plot_bgcolor: "transparent",
        xaxis: { ticksuffix: "%", gridcolor: "#e5edf5", fixedrange: true, rangemode: "tozero" },
        yaxis: { fixedrange: true },
        font: {
          family: "Segoe UI, Microsoft YaHei, sans-serif",
          size: 12,
          color: "#35516a",
        },
      },
      { displayModeBar: false, responsive: true },
    );
  }
  const regForm = $("#registerModelForm");
  if (regForm) {
    regForm.onsubmit = async (e) => {
      e.preventDefault();
      newModelAlgo = $("#newModelAlgo").value;
      newModelTrees = Number($("#newModelTrees").value);
      const btn = $("#registerModelBtn");
      btn.disabled = true;
      btn.textContent = "训练中…";
      try {
        const res = await api("models/" + v.info.id, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ algorithm: newModelAlgo, trees: newModelTrees }),
        });
        model = res.model;
        toast(`已注册 ${res.model}（测试 MAE ${n(res.test.mae)} 个百分点）`);
        load();
      } catch (err) {
        toast(err.message);
        btn.disabled = false;
        btn.textContent = `在快照 #${v.info.id} 上新增模型版本`;
      }
    };
  }
}

async function ensureWatchlist() {
  if (!currentUser || !v) return;
  try {
    watchlistData = await api("watchlist?run=" + v.info.id);
    if (route() === "portfolio") renderWatchlistCard();
  } catch {
    // ignore transient error
  }
}

function renderWatchlistCard() {
  const host = $("#watchlistBox");
  if (!host) return;
  const items = watchlistData?.items || [];
  if (!watch.size) {
    host.innerHTML = '<p class="watch-empty">尚未关注任何标的，点击任意行前星标 ☆ 即可跨行业跟踪。</p>';
    return;
  }
  if (!items.length) {
    host.innerHTML = `<p class="watch-empty">正在读取已关注的 ${watch.size} 只标的…</p>`;
    return;
  }
  host.innerHTML = table(
    ["标的", "代码", "所属行业", "最新收盘", "日涨跌", "30日波动", "操作"],
    items.map((item) => [
      `${star(item.code)}${esc(item.name)}`,
      esc(item.code),
      tag(item.sector),
      item.price == null ? "—" : n(item.price, item.kind === "ETF" ? 3 : 2),
      signed(item.ret),
      pct(item.vol30),
      `<button type="button" class="link" data-sector="${esc(item.sector)}" data-jump="overview">查看行业 →</button>`,
    ]),
  );
}

function portfolio() {
  const b = v.basket;
  const hasBasket = b && Array.isArray(b.basket) && b.basket.length >= 2;
  const bs = b?.summary;
  const lines = hasBasket
    ? [
        line("三股等权", b.day, b.basket, colors[0]),
        line(v.meta[0].name, b.day, b.etf, colors[1], 1),
      ]
    : [];
  const events = [];
  for (const m of v.comparison.metrics) {
    const seq = v.comparison.vol[m.code];
    seq.forEach((x, i) => {
      if (i && x != null && x >= threshold && seq[i - 1] != null && seq[i - 1] < threshold)
        events.push([esc(v.comparison.days[i]), esc(m.name), pct(x), pct(threshold)]);
    });
  }
  events.sort((a, b) => b[0].localeCompare(a[0]));
  $("#content").innerHTML =
    `<div class="grid"><article class="panel"><h2>等权组合与行业 ETF</h2>${
      hasBasket
        ? `${legend(lines, "basket")}<div class="chart" id="basket"></div>
 <p class="note">仅取四只标的均有收盘价的日期（${bs?.days || b.day.length} 个共同交易日）。首日按三只个股各 1/3 建仓，每月最后一个共同交易日收盘再平衡。起点 100，未计税费与滑点。固定样本存在选择偏差。</p>`
        : '<p class="callout">当前时间区间内四只标的共同交易日不足两天，请扩大日期范围后查看组合回测。</p>'
    }</article>
 <article class="panel"><h2>组合区间收益</h2>${
   hasBasket
     ? `<p class="value">${signed(b.basket.at(-1) - 100)}</p>
 <p class="note">同期 ETF 收益　${signed(b.etf.at(-1) - 100)}</p><p class="callout">三股等权组合相对 ETF 收益差为 ${n(b.basket.at(-1) - b.etf.at(-1))} 个百分点。</p>`
     : '<p class="note">暂无可计算的组合区间收益。</p>'
 }
 <h3 style="margin-top:20px">本行业自选</h3>${v.meta.map((m) => `<div class="spread" style="margin-top:10px"><span>${star(m.code)}${esc(m.name)}</span><small>${esc(m.code)}</small></div>`).join("")}<p class="note">星标与阈值已按当前账号加密保存至数据库。已关注 ${watch.size} 只标的。</p></article></div>
 ${
   bs
     ? `<article class="panel"><h2>回测风险收益对照</h2>${table(
         ["策略", "区间收益", "年化波动率", "最大回撤", "收益波动比"],
         [
           [
             "三股等权（按月再平衡）",
             signed(bs.basket_gain),
             pct(bs.basket_vol),
             pct(bs.basket_draw),
             n(bs.basket_ratio),
           ],
           [
             esc(v.meta[0].name),
             signed(bs.etf_gain),
             pct(bs.etf_vol),
             pct(bs.etf_draw),
             n(bs.etf_ratio),
           ],
         ],
       )}<p class="note">收益波动比为年化收益与年化波动率之比（无风险利率取 0），用于同区间风险调整表现横向对比。</p></article>`
     : ""
 }
 <article class="panel"><div class="spread"><div><h2>跨行业自选关注总表</h2><p class="sub">汇总当前用户在全部五个行业已关注的标的及最新快照行情。</p></div>${tag("已关注 " + watch.size + " 只")}</div><div id="watchlistBox"></div></article>
 <article class="panel"><div class="spread"><div><h2>波动预警　${tag(events.length + " 次上穿", events.length ? "warn" : "good")}</h2><p class="sub">回看本行业 30 日滚动波动率首次从下方达到阈值的日期。连续超限只记录一次。${events.length ? `最近触发：${events[0][0]}（${events[0][1]}）` : ""}</p></div><form id="alertForm" class="cluster">阈值 <input id="threshold" aria-label="预警阈值" required type="number" min="1" max="300" value="${threshold}"> % <button type="submit">更新预警</button></form></div>
 ${events.length ? table(["触发日期", "标的", "年化波动率", "触发阈值"], events) : '<p class="note">本区间没有检测到上穿事件。</p>'}</article>`;
  if (hasBasket) plot("basket", lines, "");
  renderWatchlistCard();
  if (watch.size && (!watchlistData || watchlistData.run !== v.info.id)) ensureWatchlist();
  $("#alertForm").onsubmit = (e) => {
    e.preventDefault();
    threshold = Number($("#threshold").value);
    saveSettings();
    portfolio();
  };
}

function renderDictionaryHtml() {
  if (!dictData) return "";
  const kw = dictQuery.trim().toLowerCase();
  const match = (...parts) =>
    !kw || parts.some((p) => String(p || "").toLowerCase().includes(kw));
  const marketTables = (dictData.tables || []).filter((t) =>
    match(t.table, t.desc, t.keys, t.fields),
  );
  const secTables = (dictData.security_tables || []).filter((t) =>
    match(t.table, t.desc, t.keys, t.fields),
  );
  const indicators = (dictData.indicators || []).filter((x) =>
    match(x.name, x.formula, x.unit),
  );
  return `<article class="panel"><div class="spread"><div><h2>数据字典与指标口径</h2><p class="sub">覆盖 ${dictData.tables.length} 张行情分析表、${(dictData.security_tables || []).length} 张独立安全审计表与 ${dictData.indicators.length} 项核心指标。</p></div><input id="dictSearch" class="dict-search" type="search" placeholder="筛选表名、字段或指标…" value="${esc(dictQuery)}" aria-label="筛选数据字典" /></div>
    <h3 class="dict-subhead">行情与研究数据库（market.db）</h3>
    ${marketTables.length ? table(["表名", "用途", "主键 / 索引", "关键字段"], marketTables.map((t) => [esc(t.table), esc(t.desc), esc(t.keys), esc(t.fields)])) : '<p class="note">无匹配数据表。</p>'}
    ${secTables.length ? `<h3 class="dict-subhead">独立账号与审计数据库（accounts.db，不随行情恢复回滚）</h3>${table(["表名", "用途", "主键 / 索引", "关键字段"], secTables.map((t) => [esc(t.table), esc(t.desc), esc(t.keys), esc(t.fields)]))}` : ""}
    <h3 class="dict-subhead">核心分析指标口径</h3>
    ${indicators.length ? table(["指标名称", "计算公式与口径", "单位"], indicators.map((x) => [esc(x.name), esc(x.formula), esc(x.unit)])) : '<p class="note">无匹配指标定义。</p>'}
  </article>`;
}

async function runLookup() {
  lookupLoading = true;
  lookupError = "";
  if (route() === "lookup") lookup();
  try {
    const qs = new URLSearchParams({
      code: lookupCode.trim(),
      compare: lookupCompare.trim(),
      days: String(lookupDays),
    });
    lookupResult = await api("lookup?" + qs);
  } catch (err) {
    lookupResult = null;
    lookupError = err.message;
  } finally {
    lookupLoading = false;
    if (route() === "lookup") lookup();
  }
}

function lookup() {
  const presets = [
    ["600519", "000300", "贵州茅台 vs 沪深300"],
    ["512480", "512800", "半导体ETF vs 银行ETF"],
    ["510300", "510500", "沪深300ETF vs 中证500ETF"],
    ["159915", "000300", "创业板ETF vs 沪深300"],
    ["600036", "512800", "招商银行 vs 银行ETF"],
  ];
  const r = lookupResult;
  const pInfo = r?.primary;
  const cInfo = r?.compare;
  const pm = pInfo?.metrics;
  const cm = cInfo?.metrics;
  const lines = r
    ? [
        line(
          `${pInfo.name} (${pInfo.code})`,
          r.days,
          r.nav[pInfo.code],
          colors[0],
          0,
        ),
        ...(cInfo
          ? [
              line(
                `${cInfo.name} (${cInfo.code})`,
                r.days,
                r.nav[cInfo.code],
                colors[1],
                1,
              ),
            ]
          : []),
      ]
    : [];
  $("#content").innerHTML = `
    <article class="panel">
      <div class="spread"><div><h2>任意 A 股 / ETF 代码快查</h2><p class="sub">库内标的毫秒级直出（支持离线演示）；库外任意 6 位代码将实时调用公开接口抓取后复权日线并缓存 5 分钟。</p></div>${pInfo ? tag(pInfo.origin, "good") : ""}</div>
      <form class="inline-form" id="lookupForm">
        <label>主代码<input id="lookupCode" type="text" required pattern="\\d{6}" maxlength="6" placeholder="如 510300" value="${esc(lookupCode)}" /></label>
        <label>对比代码（可选）<input id="lookupCompare" type="text" pattern="\\d{6}" maxlength="6" placeholder="如 000300" value="${esc(lookupCompare)}" /></label>
        <label>时间窗<select id="lookupDays">${options([["90", "近 3 月"], ["180", "近半年"], ["365", "近 1 年"], ["730", "近 2 年"]], String(lookupDays))}</select></label>
        <button type="submit" class="primary" ${lookupLoading ? "disabled" : ""}>${lookupLoading ? "查询中…" : "查询对比"}</button>
      </form>
      <div class="preset-row">${presets.map(([a, b, label]) => `<button type="button" class="preset-btn" data-preset-code="${a}" data-preset-compare="${b}">${esc(label)}</button>`).join("")}</div>
      ${lookupError ? `<p class="auth-error" style="margin-top:12px">${esc(lookupError)}</p>` : ""}
    </article>
    ${
      pm
        ? `${boxes([
            [`${esc(pInfo.name)} 最新收盘`, n(pm.latest_price, pInfo.kind === "ETF" ? 3 : 2)],
            ["区间收益", signed(pm.gain)],
            ["年化波动率", pct(pm.vol)],
            ["最大回撤", pct(pm.draw)],
          ])}
          <article class="panel">
            <div class="spread"><h2>归一化走势对比（起点 = 100）</h2>${r.spread != null ? tag(`相对 ${cInfo.name} ${r.spread >= 0 ? "+" : ""}${n(r.spread)} 百分点`, r.spread >= 0 ? "good" : "warn") : tag(`${pm.first} 至 ${pm.last}`)}</div>
            ${legend(lines, "lookupPlot")}
            <div class="chart" id="lookupPlot"></div>
            <p class="note">共 ${pm.count} 个有效交易日（${esc(pm.first)} 至 ${esc(pm.last)}）。${cInfo ? `对比标的 ${esc(cInfo.name)}（${esc(cInfo.code)}，来源：${esc(cInfo.origin)}）同期收益 ${n(cm.gain)}%，年化波动率 ${pct(cm.vol)}，最大回撤 ${pct(cm.draw)}。` : ""}此查询不影响已发布的分析快照与导出报告。</p>
          </article>
          <article class="panel"><h2>最近 10 个交易日（${esc(pInfo.name)}）</h2>${table(
            ["交易日", "收盘价", "后复权收盘", "成交量", "日涨跌"],
            r.recent.map((row) => [
              esc(row.day),
              n(row.price, pInfo.kind === "ETF" ? 3 : 2),
              n(row.adj, 3),
              n(row.volume, 0),
              signed(row.ret),
            ]),
          )}</article>`
        : `<div class="panel loading"><p>${lookupLoading ? "正在读取行情数据…" : "输入 6 位代码或点击上方快捷样例开始查询。"}</p></div>`
    }`;
  if (r && lines.length) plot("lookupPlot", lines, "");
  $("#lookupForm").onsubmit = (e) => {
    e.preventDefault();
    lookupCode = $("#lookupCode").value.trim();
    lookupCompare = $("#lookupCompare").value.trim();
    lookupDays = Number($("#lookupDays").value);
    runLookup();
  };
}

function renderGroupsPanel() {
  return `<article class="panel"><div class="spread"><div><h2>研究行业池管理</h2><p class="sub">默认保留 5 个内置行业；管理员可新增自定义行业组（1 只 ETF + 3 只代表股），保存于加密配置中，下次采集后自动出现在顶部导航与全链路分析中。</p></div>${tag(groupsList.length + " 个行业组")}</div>
    ${table(
      ["行业", "类型", "跟踪指数", "行业 ETF", "三只代表性个股", "操作"],
      groupsList.map((g) => [
        esc(g.sector),
        g.builtin ? tag("内置", "muted") : tag("自定义", "good"),
        esc(g.track),
        `${esc(g.etf.code)} ${esc(g.etf.name)}`,
        g.stocks.map((s) => `${esc(s.code)} ${esc(s.name)}`).join("、"),
        g.builtin
          ? '<small>内置保留</small>'
          : isAdmin()
            ? `<button type="button" class="link" data-del-group="${esc(g.sector)}">删除</button>`
            : '<small>—</small>',
      ]),
    )}
    ${
      isAdmin()
        ? `<div class="section-divider"></div><form class="group-form" id="addGroupForm">
            <input type="text" id="grpSector" required maxlength="12" placeholder="新行业名（如：券商）" aria-label="行业名称" />
            <input type="text" id="grpTrack" required maxlength="40" placeholder="跟踪指数（如：中证全指证券）" aria-label="跟踪指数" />
            <input type="text" id="grpEtfCode" required pattern="\\d{6}" maxlength="6" placeholder="ETF 代码（如 512880）" aria-label="ETF代码" />
            <input type="text" id="grpEtfName" required maxlength="20" placeholder="ETF 名称（如 证券ETF）" aria-label="ETF名称" />
            <input type="text" id="grpS1Code" required pattern="\\d{6}" maxlength="6" placeholder="个股1代码" aria-label="代表股1代码" />
            <input type="text" id="grpS1Name" required maxlength="20" placeholder="个股1名称" aria-label="代表股1名称" />
            <input type="text" id="grpS2Code" required pattern="\\d{6}" maxlength="6" placeholder="个股2代码" aria-label="代表股2代码" />
            <input type="text" id="grpS2Name" required maxlength="20" placeholder="个股2名称" aria-label="代表股2名称" />
            <input type="text" id="grpS3Code" required pattern="\\d{6}" maxlength="6" placeholder="个股3代码" aria-label="代表股3代码" />
            <input type="text" id="grpS3Name" required maxlength="20" placeholder="个股3名称" aria-label="代表股3名称" />
            <div class="span-2" style="display:flex;align-items:center;gap:8px;font-size:12px;color:#60738c">保存后点击上方“更新真实行情”即可生成含新行业的快照；现有快照与报告不受影响。</div>
            <div class="span-4"><button type="submit" class="primary">新增自定义行业组</button></div>
          </form>`
        : '<p class="readonly-hint">当前为普通用户，仅可查看行业研究池；增删自定义行业需管理员权限。</p>'
    }</article>`;
}

function jobs() {
  const q = state.current?.quality,
    mode = (m) => (m == "market" ? "真实行情" : "模拟回放"),
    reasonMap = {
      manual: "手动",
      auto: "自动",
      scheduled: "定时",
      "pre-restore": "恢复前保护",
    },
    busy = state.jobs[0]?.status == "运行中";
  const runs = state.runs || [];
  if (runs.length >= 2 && (!compareBefore || !compareAfter)) {
    compareAfter = runs[0].id;
    compareBefore = runs.find((r) => r.mode === runs[0].mode && r.id !== runs[0].id)?.id || runs[1].id;
  }
  const tls = secStatus?.tls;
  const enc = secStatus?.settings_encryption;
  const authInfo = secStatus?.auth;
  const bp = secStatus?.backup_policy;
  const outcomeTag = (out) =>
    tag(out, out === "成功" ? "good" : out === "失败" ? "danger" : "warn");
  $("#content").innerHTML =
    `<article class="panel"><div class="spread"><div><h2>自动采集</h2><p class="sub">${state.next ? "服务运行期间每日 18:00（上海时间）执行" + mode(state.schedule) + "，启动时补采。" : "自动采集已关闭。"}手动点击“更新真实行情”将直接请求至当天，日线按日期缓存，失败后可重试。</p></div>${
      isAdmin()
        ? `<div class="cluster"><button data-action="demo" ${busy ? "disabled" : ""}>模拟回放</button><button class="primary" data-action="market" ${busy ? "disabled" : ""}>更新真实行情</button></div>`
        : tag("仅管理员可发起采集", "muted")
    }</div>
 ${
   state.jobs.length
     ? table(
         ["任务时间", "模式", "状态", "结果", "快照"],
         state.jobs.map((j) => [
           esc(j.started.slice(0, 19).replace("T", " ")),
           mode(j.mode),
           tag(j.status, j.status == "完成" ? "good" : "warn"),
           esc(j.message),
           j.run ? "#" + j.run : "—",
         ]),
       )
     : '<p class="note">暂无任务</p>'
 }</article>
 ${
   q
     ? `${boxes([
         ["原始记录", n(q.input, 0)],
         ["清洗后记录", n(q.clean, 0)],
         ["缺失交易日合计", q.missing],
         ["保留的大幅波动", q.extreme],
       ])}
 <article class="panel"><h2>最新快照 #${state.current.id}　质量检查</h2>
 <p class="note">${q.first} 至 ${q.last}。覆盖 ${q.symbols} 只标的和 ${q.sessions} 个交易日。删除精确重复 ${q.duplicates} 条，隔离冲突 ${q.conflict} 条、无效值 ${q.invalid} 条、未匹配代码 ${q.unknown} 条。单日涨跌幅绝对值大于 10% 的记录会保留并标注。</p>
 <p class="note">来源为${state.current.mode == "demo" ? "固定种子模拟数据" : "腾讯证券日线，含 AKShare 腾讯接口"}。按代码连接标的表，将收盘价透视为日期 × 标的矩阵。缺口不会填零。清洗后缺口统计包含剔除的无效记录。</p>
 <details><summary>逐标的质量统计</summary>${table(
   ["代码", "名称", "缺失日", "大幅波动"],
   Object.entries(q.by_code).map(([k, m]) => [
     esc(k),
     esc(state.names?.[k] || "—"),
     m.missing,
     m.large,
   ]),
 )}</details></article>
 <article class="panel"><h2>历史快照与版本对比</h2>${table(
   ["编号", "创建时间", "来源", "查看"],
   runs.map((r) => [
     "#" + r.id,
     esc(r.created),
     mode(r.mode),
     `<button data-run="${r.id}">打开</button>`,
   ]),
 )}
 ${
   runs.length >= 2
     ? `<div class="section-divider"></div><form class="inline-form" id="compareForm">
         <label>基准快照<select id="compareBefore">${options(runs.map((r) => [r.id, `#${r.id} · ${mode(r.mode)}`]), compareBefore)}</select></label>
         <label>目标快照<select id="compareAfter">${options(runs.map((r) => [r.id, `#${r.id} · ${mode(r.mode)}`]), compareAfter)}</select></label>
         <button type="submit">对比差异</button>
       </form>
       ${
         compareResult
           ? `<div class="compare-grid">
               <div class="compare-item"><small>新增行情行</small><b>${n(compareResult.added, 0)}</b></div>
               <div class="compare-item"><small>删除行情行</small><b>${n(compareResult.removed, 0)}</b></div>
               <div class="compare-item"><small>复权 / 成交量修订</small><b>${n(compareResult.revised, 0)}</b></div>
               <div class="compare-item"><small>完全一致</small><b>${n(compareResult.same, 0)}</b></div>
             </div><p class="note">对比快照 #${compareResult.before} → #${compareResult.after}（同源逐日逐标的比对，用于追踪复权修订与增量入库）。</p>`
           : '<p class="note">选择两期同源快照点击“对比差异”，核查历史复权修订和新增交易日。</p>'
       }`
     : '<p class="note">至少保留两个同源快照后可进行版本差异对比。</p>'
 }</article>`
     : ""
 }
 ${
   secStatus
     ? `<article class="panel"><div class="spread"><div><h2>安全与加密状态</h2><p class="sub">展示当前服务的传输加密、敏感字段加密存储、身份认证与备份策略。</p></div>${tag(secStatus.transport, "good")}</div>
       <div class="kv-grid">
         <div class="kv-card"><small>传输层 TLS 证书</small><strong>${tls?.exists ? esc(tls.algorithm) : "未加载"}</strong><span>${tls?.exists ? `有效期至 ${esc(tls.not_after.slice(0, 10))}` : "通过 launch.py 启动 HTTPS"}</span>${tls?.fingerprint ? `<span>指纹 ${esc(tls.fingerprint)}</span>` : ""}</div>
         <div class="kv-card"><small>偏好字段加密存储</small><strong>${enc ? `${enc.encrypted} / ${enc.total} 条已加密` : "—"}</strong><span>${esc(enc?.algorithm || "")}</span></div>
         <div class="kv-card"><small>身份认证与会话</small><strong>${esc(authInfo?.password_hash || "")} · ${esc(authInfo?.session_digest || "")}</strong><span>${esc(authInfo?.cookie || "")} · ${authInfo?.ttl_hours || 8}h</span></div>
         <div class="kv-card"><small>备份保护策略</small><strong>${esc(bp?.scheduled || "")}</strong><span>${esc(bp?.auto || "")}${bp?.last_scheduled ? `<br>最近定时：${esc(bp.last_scheduled.slice(0, 19).replace("T", " "))}` : ""}</span></div>
       </div></article>`
     : ""
 }
 ${groupsList.length ? renderGroupsPanel() : ""}
 <article class="panel"><div class="spread"><div><h2>数据库备份与恢复</h2><p class="sub">每次采集后自动备份，每日 20:00 后执行定时备份；恢复前自动创建保护快照并校验一致性。</p></div>${isAdmin() ? `<button data-action="backup" ${busy ? "disabled" : ""}>立即备份</button>` : tag("仅管理员可操作", "muted")}</div>
 ${
   !isAdmin()
     ? '<p class="note">当前为普通用户账号，备份列表与恢复操作仅限管理员执行。</p>'
     : backups.length
       ? table(
           ["备份文件", "方式", "快照 / 清洗行", "大小", "校验", "操作"],
           backups.map((b) => [
             esc(b.name),
             reasonMap[b.reason] || esc(b.reason),
             `${b.runs} / ${n(b.clean_quotes, 0)}`,
             n((b.size || 0) / 1024, 1) + " KB",
             tag(b.integrity == "ok" ? "正常" : b.integrity, b.integrity == "ok" ? "good" : "warn"),
             `<button data-restore="${esc(b.name)}" ${busy ? "disabled" : ""}>恢复</button>`,
           ]),
         )
       : '<p class="note">暂无备份记录，点击“立即备份”可创建首个校验快照。</p>'
 }</article>
 ${
   isAdmin()
     ? `<article class="panel"><div class="spread"><div><h2>用户与权限管理</h2><p class="sub">区分管理员与普通用户角色；停用或变更角色后目标用户的现有会话将立即失效。</p></div>${tag(usersList.length + " 个账号")}</div>
       ${table(
         ["ID", "用户名", "角色", "状态", "操作"],
         usersList.map((u) => {
           const self = u.id === currentUser.id;
           return [
             "#" + u.id,
             esc(u.username) + (self ? "　" + tag("当前账号") : ""),
             self
               ? tag(roleLabel(u.role), "admin")
               : `<select class="table-select" data-role-for="${u.id}" aria-label="${esc(u.username)} 角色">${options([["user", "普通用户"], ["admin", "管理员"]], u.role)}</select>`,
             self
               ? tag("启用", "good")
               : `<select class="table-select" data-active-for="${u.id}" aria-label="${esc(u.username)} 状态">${options([["1", "启用"], ["0", "停用"]], u.active ? "1" : "0")}</select>`,
             self
               ? '<small>不可修改自身</small>'
               : `<button type="button" data-save-user="${u.id}">保存</button>`,
           ];
         }),
       )}
       <div class="section-divider"></div>
       <form class="inline-form" id="createUserForm">
         <input type="text" id="newUsername" required minlength="2" maxlength="32" pattern="[\\w.-]{2,32}" placeholder="新用户名" aria-label="新用户名" />
         <input type="password" id="newUserPassword" required minlength="8" maxlength="128" placeholder="初始密码（≥8位）" aria-label="初始密码" />
         <select id="newUserRole" aria-label="新用户角色">${options([["user", "普通用户"], ["admin", "管理员"]], "user")}</select>
         <button type="submit" class="primary">新增用户</button>
       </form></article>
       <article class="panel"><div class="spread"><div><h2>操作审计日志</h2><p class="sub">记录登录、权限变更、模型注册/启停、备份恢复与偏好更新，独立存储在 accounts.db。</p></div><div class="cluster"><select id="auditActionFilter" aria-label="筛选审计动作">${options(AUDIT_ACTIONS.map((a) => [a, a || "全部动作"]), auditFilter)}</select><button type="button" data-action="refresh-audit">刷新</button></div></div>
       ${
         auditLogs.length
           ? table(
               ["时间", "操作者", "角色", "动作", "目标", "结果", "说明"],
               auditLogs.map((l) => [
                 esc(String(l.at || "").slice(0, 19).replace("T", " ")),
                 esc(l.actor),
                 esc(roleLabel(l.role)),
                 esc(l.action),
                 esc(l.target || "—"),
                 outcomeTag(l.outcome),
                 esc(l.detail || "—"),
               ]),
             )
           : '<p class="note">暂无匹配的审计记录。</p>'
       }</article>`
     : ""
 }
 <div id="dictContainer">${renderDictionaryHtml()}</div>
 <article class="panel"><h2>最近采集日志</h2><div class="event-table">${table(
   ["时间", "任务", "事件"],
   state.events.map((e) => [esc(e.at), "#" + e.job, esc(e.message)]),
 )}</div></article>`;

  const cf = $("#compareForm");
  if (cf) {
    cf.onsubmit = async (e) => {
      e.preventDefault();
      compareBefore = Number($("#compareBefore").value);
      compareAfter = Number($("#compareAfter").value);
      try {
        const diff = await api(`compare?before=${compareBefore}&after=${compareAfter}`);
        compareResult = { ...diff, before: compareBefore, after: compareAfter };
        jobs();
      } catch (err) {
        toast(err.message);
      }
    };
  }
  const agf = $("#addGroupForm");
  if (agf) {
    agf.onsubmit = async (e) => {
      e.preventDefault();
      try {
        const res = await api("groups", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            sector: $("#grpSector").value.trim(),
            track: $("#grpTrack").value.trim(),
            etf: { code: $("#grpEtfCode").value.trim(), name: $("#grpEtfName").value.trim() },
            stocks: [
              { code: $("#grpS1Code").value.trim(), name: $("#grpS1Name").value.trim() },
              { code: $("#grpS2Code").value.trim(), name: $("#grpS2Name").value.trim() },
              { code: $("#grpS3Code").value.trim(), name: $("#grpS3Name").value.trim() },
            ],
          }),
        });
        groupsList = res.groups || [];
        toast(`已新增行业“${res.created}”，点击“更新真实行情”后生效`);
        jobs();
      } catch (err) {
        toast(err.message);
      }
    };
  }
  const cuf = $("#createUserForm");
  if (cuf) {
    cuf.onsubmit = async (e) => {
      e.preventDefault();
      try {
        await api("users", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            username: $("#newUsername").value.trim(),
            password: $("#newUserPassword").value,
            role: $("#newUserRole").value,
          }),
        });
        toast("已创建账号");
        load();
      } catch (err) {
        toast(err.message);
      }
    };
  }
}

async function load() {
  if (!currentUser) {
    await boot();
    return;
  }
  clearTimeout(timer);
  const id = ++requestId;
  try {
    const [, s] = await Promise.all([syncSettings(), api("state")]);
    if (id !== requestId) return;
    state = s;
    const busy = state.jobs[0]?.status == "运行中";
    if (busy || (!s.jobs.length && s.schedule !== "manual"))
      timer = setTimeout(load, 3000);
    if (route() == "lookup") {
      toolbar();
      lookup();
      if (!lookupResult && !lookupLoading && !lookupError) runLookup();
      return;
    }
    if (route() == "jobs") {
      const jobsReqs = [
        dictData ? Promise.resolve(dictData) : api("dictionary").catch(() => null),
        api("security-status").catch(() => null),
        api("groups").catch(() => ({ groups: [] })),
        isAdmin() ? api("backups").catch(() => []) : Promise.resolve([]),
        isAdmin() ? api("users").catch(() => []) : Promise.resolve([]),
        isAdmin()
          ? api("audit?" + new URLSearchParams({ limit: "60", action: auditFilter })).catch(() => [])
          : Promise.resolve([]),
      ];
      const [dInfo, sInfo, gInfo, bList, uList, aList] = await Promise.all(jobsReqs);
      if (id !== requestId) return;
      dictData = dInfo;
      secStatus = sInfo;
      groupsList = gInfo?.groups || [];
      backups = bList;
      usersList = uList;
      auditLogs = aList;
      toolbar();
      jobs();
      return;
    }
    if (!state.current) {
      toolbar();
      $("#content").innerHTML =
        `<div class="panel loading"><h2>${busy ? "正在准备首个行情快照" : "尚无可用行情"}</h2><p>${esc(state.jobs[0]?.message || "启动后将自动采集 21 只标的的历史日线。")}</p><a href="#jobs" class="btn">查看采集日志</a> ${isAdmin() ? `<button data-action="demo" ${busy ? "disabled" : ""}>模拟回放</button>` : ""}</div>`;
      return;
    }
    if (!run) run = state.current.id;
    if (!start && range != "all") chooseRange("1Y");
    const response = await api("view?" + new URLSearchParams(currentFilter()));
    if (id !== requestId) return;
    v = response;
    if (!start) start = v.requested[0];
    if (!end) end = v.requested[1];
    page = 1;
    toolbar();
    ({ overview, records, models, portfolio })[route()]();
  } catch (error) {
    if (id !== requestId || !currentUser) return;
    v = null;
    if (state) toolbar();
    $("#content").innerHTML =
      `<div class="panel loading"><h2>无法显示当前结果</h2><p>${esc(error.message)}</p><button data-action="reset">重置筛选</button> <a class="btn" href="#jobs">数据中心</a></div>`;
  }
}

async function boot() {
  try {
    const s = await api("session", { skipAuthRedirect: true });
    if (!s.user) {
      showAuthGate(Boolean(s.setup));
      return;
    }
    currentUser = s.user;
    needSetup = false;
    $("#authGate").hidden = true;
    $("#authGate").innerHTML = "";
    $("#content").hidden = false;
    renderHeaderChrome();
    loadLocalPrefs();
    load();
  } catch (err) {
    $("#content").innerHTML = `<div class="panel loading"><h2>服务连接失败</h2><p>${esc(err.message)}</p><button data-action="retry-boot">重试</button></div>`;
  }
}

async function launch(mode, trees = "48") {
  await api("collect/" + mode + "?trees=" + trees, { method: "POST" });
  run = 0;
  start = "";
  v = null;
  filter = "";
  if (route() != "jobs") location.hash = "jobs";
  else load();
}

document.addEventListener("click", async (e) => {
  const btn = e.target.closest("button");
  if (!btn || (btn.type == "submit" && btn.form)) return;
  const d = btn.dataset;
  try {
    if (d.action === "retry-boot") {
      boot();
      return;
    }
    if (d.action === "logout") {
      await api("logout", { method: "POST", skipAuthRedirect: true }).catch(() => {});
      if (location.hash && location.hash !== "#overview") {
        history.replaceState(null, "", "#overview");
      }
      showAuthGate(false);
      toast("已安全退出");
      return;
    }
    if (d.action === "change-password") {
      openPasswordDialog();
      return;
    }
    if (d.sector) {
      sector = d.sector;
      filter = "";
      if (d.jump === "overview") location.hash = "overview";
      else load();
    }
    if (d.range) {
      chooseRange(d.range);
      load();
    }
    if (d.metric) {
      metric = d.metric;
      overview();
    }
    if (d.period) {
      period = d.period;
      overview();
    }
    if (d.toggle != null) {
      const hidden = btn.classList.toggle("off");
      Plotly.restyle(d.id, { visible: !hidden }, [Number(d.toggle)]);
    }
    if (d.star) {
      watch.has(d.star) ? watch.delete(d.star) : watch.add(d.star);
      await saveSettings();
      if (route() == "portfolio") {
        portfolio();
        ensureWatchlist();
      } else {
        overview();
      }
    }
    if (d.row != null) detail(v.records[Number(d.row)]);
    if (d.page) {
      page = Number(d.page);
      records();
    }
    if (d.model) {
      const m = v.models.find((m) => m.model == d.model);
      await api("models/" + v.info.id + "/" + encodeURIComponent(m.model), {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ enabled: !m.enabled }),
      });
      load();
    }
    if (d.run) {
      run = Number(d.run);
      filter = "";
      range = "all";
      start = "";
      end = "";
      if (route() == "overview") load();
      else location.hash = "overview";
    }
    if (d.restore) {
      if (!confirm(`确定恢复备份 ${d.restore} 吗？系统会先自动备份当前状态。`))
        return;
      const res = await api(
        "backups/" + encodeURIComponent(d.restore) + "/restore",
        { method: "POST" },
      );
      run = 0;
      start = "";
      end = "";
      v = null;
      settingsLoaded = false;
      watchlistData = null;
      compareResult = null;
      toast(`已恢复备份（${res.runs} 个快照，校验正常）`);
      load();
    }
    if (d.saveUser) {
      const uid = Number(d.saveUser);
      const role = document.querySelector(`[data-role-for="${uid}"]`).value;
      const active = document.querySelector(`[data-active-for="${uid}"]`).value === "1";
      await api(`users/${uid}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ role, active }),
      });
      toast("已更新账号权限并注销该用户现有会话");
      load();
    }
    if (d.action == "toggle-ma") {
      showMA = !showMA;
      overview();
    }
    if (d.action == "backup") {
      const created = await api("backups", { method: "POST" });
      toast(`已创建备份 ${created.name}`);
      load();
    }
    if (d.presetCode) {
      lookupCode = d.presetCode;
      lookupCompare = d.presetCompare || "";
      runLookup();
      return;
    }
    if (d.delGroup) {
      if (!confirm(`确定移除自定义行业“${d.delGroup}”吗？已有历史快照不受影响。`)) return;
      const res = await api("groups/" + encodeURIComponent(d.delGroup), { method: "DELETE" });
      groupsList = res.groups || [];
      toast(`已移除自定义行业“${res.deleted}”`);
      jobs();
      return;
    }
    if (d.action == "refresh-audit") {
      auditLogs = await api("audit?" + new URLSearchParams({ limit: "60", action: auditFilter }));
      jobs();
    }
    if (d.action == "reset") {
      run = 0;
      filter = "";
      range = "1Y";
      start = "";
      end = "";
      load();
    }
    if (d.action == "close") $("#detail").close();
    if (d.action == "sort") {
      sortAsc = !sortAsc;
      page = 1;
      records();
    }
    if (["demo", "market"].includes(d.action)) await launch(d.action);
    if (d.action == "train")
      await launch(v.info.mode, v.info.summary.trees == 48 ? "80" : "48");
  } catch (e) {
    toast(e.message);
  }
});

document.addEventListener("change", async (e) => {
  if (e.target.id == "filter") {
    filter = e.target.value;
    load();
  }
  if (e.target.id == "symbol") {
    symbol = e.target.value;
    models();
  }
  if (e.target.id == "model") {
    model = e.target.value;
    models();
  }
  if (e.target.id == "auditActionFilter") {
    auditFilter = e.target.value;
    try {
      auditLogs = await api("audit?" + new URLSearchParams({ limit: "60", action: auditFilter }));
      jobs();
    } catch (err) {
      toast(err.message);
    }
  }
});

document.addEventListener("input", (e) => {
  if (e.target.id === "dictSearch") {
    dictQuery = e.target.value;
    const container = $("#dictContainer");
    if (container) {
      const pos = e.target.selectionStart;
      container.innerHTML = renderDictionaryHtml();
      const input = $("#dictSearch");
      if (input) {
        input.focus();
        input.setSelectionRange(pos, pos);
      }
    }
  }
});

addEventListener("hashchange", () => {
  if (!currentUser) return;
  filter = "";
  const r = route();
  if (
    r !== "jobs" &&
    r !== "lookup" &&
    v &&
    state &&
    state.jobs[0]?.status !== "运行中" &&
    v.sector === sector &&
    v.info.id === (run || state.current?.id) &&
    start &&
    end &&
    v.requested[0] === start &&
    v.requested[1] === end &&
    !(v.filter_code || v.filter_kind)
  ) {
    page = 1;
    toolbar();
    ({ overview, records, models, portfolio })[r]();
    return;
  }
  load();
});

boot();
