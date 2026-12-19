const $ = (s) => document.querySelector(s);
const colors = ["#185FD5", "#009888", "#e08518", "#8b56cf", "#879ab4"];
const titles = {
  overview: "行业对比",
  records: "行情明细",
  models: "波动预测",
  portfolio: "组合回测",
  jobs: "数据中心",
};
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
let state,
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
  dictData = null;
const watch = new Set(JSON.parse(localStorage.watch || "[]"));
let threshold = Number(localStorage.threshold || 30);
async function syncSettings() {
  if (settingsLoaded) return;
  settingsLoaded = true;
  try {
    const s = await api("settings");
    if (Array.isArray(s.watch)) {
      watch.clear();
      s.watch.forEach((c) => watch.add(c));
      localStorage.watch = JSON.stringify([...watch]);
    }
    if (typeof s.threshold === "number" && Number.isFinite(s.threshold) && s.threshold >= 1) {
      threshold = s.threshold;
      localStorage.threshold = threshold;
    }
  } catch {
    // Fallback to localStorage
  }
}
function saveSettings() {
  localStorage.watch = JSON.stringify([...watch]);
  localStorage.threshold = threshold;
  api("settings", {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ watch: [...watch], threshold }),
  }).catch(() => {});
}
const route = () =>
  Object.hasOwn(titles, location.hash.slice(1))
    ? location.hash.slice(1)
    : "overview";
function toast(msg) {
  let t = $("#toast");
  t.hidden = false;
  t.textContent = msg;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => (t.hidden = true), 3500);
}
async function api(url, opts) {
  const r = await fetch("/api/" + url, opts);
  const json = await r.json().catch(() => null);
  if (!r.ok)
    throw Error(
      typeof json?.detail == "string"
        ? json.detail
        : `请求失败（HTTP ${r.status}），请检查日期与筛选条件`,
    );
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
    ? "采集进度、数据质量与历史快照"
    : c
      ? `${esc(sector)}行业　 /　 ${esc(c.days[0])} 至 ${esc(c.days.at(-1))}　 /　 ${c.common} 个共同交易日`
      : "股票与行业 ETF 风险收益对比";
  const url = "/api/view?" + new URLSearchParams(currentFilter());
  $("#toolbar").innerHTML =
    `<div class="heading"><div><h1>${titles[r]}</h1><p>${description}</p></div>${!jobs && v ? `<div class="cluster"><a class="btn" href="${url}&export=csv">${icon} 导出 CSV</a><a class="btn" href="${url}&export=xlsx">${icon} 导出 Excel</a><a class="btn primary" href="${url}&export=docx">${icon} 导出分析报告</a></div>` : ""}</div>` +
    (jobs || !q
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
    warning.length && !jobs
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
  return `<button data-star="${esc(code)}" class="star ${watch.has(code) ? "saved" : ""}" aria-label="切换自选 ${esc(code)}">${watch.has(code) ? "★" : "☆"}</button>`;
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
 <article class="panel"><div class="spread"><h2>预测与实际走势</h2>${tag("快照 #" + v.info.id + " / " + s.trees + " 棵树")}</div>
 ${rows.length ? `${legend(lines, "forecast")}<div class="chart" id="forecast"></div><p class="sub">横轴为预测发起日，目标为之后 5 个交易日日收益的样本标准差 × √252。选中区间按发起日筛选。实际值待观测或缺失时留空。</p>` : `<p class="callout">此区间没有测试预测，测试从 ${esc(s.test_start)} 开始。<button class="link" data-range="all">查看全部</button></p>`}
 </article><article class="panel"><h2>模型评估与管理</h2><p class="sub">5 个行业的 20 只研究标的　 /　 测试期 ${esc(s.test_start)} 至 ${esc(s.test_end)}　 /　 误差单位为百分点</p>
 ${table(
   [
     "模型",
     "验证 MAE",
     "测试 MAE",
     "测试 RMSE",
     "各标的平均 MAE",
     "样本数",
     "预测选择",
   ],
   v.models.map((m, i) => [
     esc(m.model) + (s.selected == m.model ? "　" + tag("验证优选") : ""),
     n(m.scores.validation.mae),
     n(m.scores.test.mae),
     n(m.scores.test.rmse),
     n(m.scores.macro_mae),
     m.scores.test.n,
     i
       ? `<button class="link" data-model="${esc(m.model)}">${m.enabled ? "停用" : "启用"}</button>`
       : "固定基线",
   ]),
 )}
 <p class="callout">${esc(v.findings.at(-1) || "")}</p><p class="note">训练期 ${esc(s.train_start)} 至 ${esc(s.train_end)}，共 ${s.train_rows} 个样本。验证期 ${esc(s.validation_start)} 至 ${esc(s.validation_end)}。每个区间末尾清除标签跨界的样本。输入为过去 5、10、20 日波动率、当日收益、10 日动量与相对成交量。停用仅影响曲线选择，历史评估保留。</p>
 <button data-action="train">用当前数据源注册 ${s.trees == 48 ? 80 : 48} 棵树的版本</button></article>
 <article class="panel"><div class="spread"><h2>特征重要性（${esc(model)}）</h2>${tag("归一化权重 %")}</div>
 ${
   importance.length
     ? `<p class="sub">反映 6 个输入特征在当前模型中的相对贡献（树模型取分裂增益权重，岭回归取标准化系数绝对值占比）。</p><div class="chart compact" id="importance"></div>`
     : `<p class="note">该历史快照（schema v${v.info.config?.schema || 1}）未记录特征权重，重新采集后即可查看各模型的特征贡献。</p>`
 }
 </article>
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
          marker: { color: "#185FD5" },
          hovertemplate: "%{y}：%{x:.2f}%<extra></extra>",
        },
      ],
      {
        margin: { l: 90, r: 48, t: 10, b: 30 },
        paper_bgcolor: "transparent",
        plot_bgcolor: "transparent",
        xaxis: { ticksuffix: "%", gridcolor: "#e5edf5", fixedrange: true },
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
 <h3 style="margin-top:20px">本行业自选</h3>${v.meta.map((m) => `<div class="spread" style="margin-top:10px"><span>${star(m.code)}${esc(m.name)}</span><small>${esc(m.code)}</small></div>`).join("")}<p class="note">星标与阈值已同步保存到数据库。已关注 ${watch.size} 只标的。</p></article></div>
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
 <article class="panel"><div class="spread"><div><h2>波动预警　${tag(events.length + " 次上穿", events.length ? "warn" : "good")}</h2><p class="sub">回看本行业 30 日滚动波动率首次从下方达到阈值的日期。连续超限只记录一次。</p></div><form id="alertForm" class="cluster">阈值 <input id="threshold" aria-label="预警阈值" required type="number" min="1" max="300" value="${threshold}"> % <button>更新预警</button></form></div>
 ${events.length ? table(["触发日期", "标的", "年化波动率", "触发阈值"], events) : '<p class="note">本区间没有检测到上穿事件。</p>'}</article>`;
  if (hasBasket) plot("basket", lines, "");
  $("#alertForm").onsubmit = (e) => {
    e.preventDefault();
    threshold = Number($("#threshold").value);
    saveSettings();
    portfolio();
  };
}
function jobs() {
  const q = state.current?.quality,
    mode = (m) => (m == "market" ? "真实行情" : "模拟回放"),
    reasonMap = { manual: "手动", auto: "自动", "pre-restore": "恢复前保护" },
    busy = state.jobs[0]?.status == "运行中";
  $("#content").innerHTML =
    `<article class="panel"><div class="spread"><div><h2>自动采集</h2><p class="sub">${state.next ? "服务运行期间每日 18:00（上海时间）执行" + mode(state.schedule) + "，启动时补采。" : "自动采集已关闭。"}日线按日期缓存，失败后可重试。</p></div><div class="cluster"><button data-action="demo" ${busy ? "disabled" : ""}>模拟回放</button><button class="primary" data-action="market" ${busy ? "disabled" : ""}>更新真实行情</button></div></div>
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
 <article class="panel"><h2>历史快照</h2>${table(
   ["编号", "创建时间", "来源", "查看"],
   state.runs.map((r) => [
     "#" + r.id,
     esc(r.created),
     mode(r.mode),
     `<button data-run="${r.id}">打开</button>`,
   ]),
 )}</article>`
     : ""
 }
 <article class="panel"><div class="spread"><div><h2>数据库备份与恢复</h2><p class="sub">每次采集完成后自动创建 SQLite 在线备份；支持手动备份与一致性校验恢复。</p></div><button data-action="backup" ${busy ? "disabled" : ""}>立即备份</button></div>
 ${
   backups.length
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
   dictData
     ? `<article class="panel"><h2>数据字典与指标口径</h2><details><summary>展开 ${dictData.tables.length} 张数据表结构与 ${dictData.indicators.length} 项指标定义</summary>
 ${table(
   ["表名", "用途", "主键 / 索引", "关键字段"],
   dictData.tables.map((t) => [esc(t.table), esc(t.desc), esc(t.keys), esc(t.fields)]),
 )}
 ${table(
   ["指标名称", "计算公式与口径", "单位"],
   dictData.indicators.map((x) => [esc(x.name), esc(x.formula), esc(x.unit)]),
 )}</details></article>`
     : ""
 }
 <article class="panel"><h2>最近采集日志</h2>${table(
   ["时间", "任务", "事件"],
   state.events.map((e) => [esc(e.at), "#" + e.job, esc(e.message)]),
 )}</article>`;
}
async function load() {
  clearTimeout(timer);
  const id = ++requestId;
  try {
    const [, s] = await Promise.all([syncSettings(), api("state")]);
    if (id !== requestId) return;
    state = s;
    const busy = state.jobs[0]?.status == "运行中";
    if (busy || (!s.jobs.length && s.schedule !== "manual"))
      timer = setTimeout(load, 3000);
    if (route() == "jobs") {
      const [bList, dInfo] = await Promise.all([
        api("backups").catch(() => []),
        dictData ? Promise.resolve(dictData) : api("dictionary").catch(() => null),
      ]);
      if (id !== requestId) return;
      backups = bList;
      dictData = dInfo;
      toolbar();
      jobs();
      return;
    }
    if (!state.current) {
      toolbar();
      $("#content").innerHTML =
        `<div class="panel loading"><h2>${busy ? "正在准备首个行情快照" : "尚无可用行情"}</h2><p>${esc(state.jobs[0]?.message || "启动后将自动采集 21 只标的的历史日线。")}</p><a href="#jobs" class="btn">查看采集日志</a> <button data-action="demo" ${busy ? "disabled" : ""}>模拟回放</button></div>`;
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
    if (id !== requestId) return;
    v = null;
    if (state) toolbar();
    $("#content").innerHTML =
      `<div class="panel loading"><h2>无法显示当前结果</h2><p>${esc(error.message)}</p><button data-action="reset">重置筛选</button> <a class="btn" href="#jobs">数据中心</a></div>`;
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
    if (d.sector) {
      sector = d.sector;
      filter = "";
      load();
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
      saveSettings();
      route() == "portfolio" ? portfolio() : overview();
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
      toast(`已恢复备份（${res.runs} 个快照，校验正常）`);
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
document.addEventListener("change", (e) => {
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
});
addEventListener("hashchange", () => {
  filter = "";
  const r = route();
  if (
    r !== "jobs" &&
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
load();
