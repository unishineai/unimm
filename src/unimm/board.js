/* One server-filtered snapshot. No API calls, HTML parsing or remote assets. */
(() => {
  "use strict";
  const byId = id => document.getElementById(id);
  const data = JSON.parse(byId("board-data").textContent);
  byId("board-data").remove();
  const owner = data.scope === "owner";
  const offline = document.documentElement.dataset.mode === "static";
  const items = new Map(data.items.map(row => [row.id, row]));
  const projects = new Map(data.projects.map(p => [p.id, p]));
  const historical = row => row.status === "expired" || row.status === "superseded";
  const current = data.items.filter(row => !historical(row));
  const risks = data.items.filter(row => (row.type === "risk" && !historical(row)) || row.status === "expired");
  const page = byId("main");
  let english = document.documentElement.lang === "en";
  let query = "";
  let filter = "";
  let category = "";
  let feedbackTimer;
  const t = (zh, en) => english ? en : zh;
  const words = {
    overview: ["项目总览", "Overview"], changes: ["变化流", "Changes"],
    review: ["待审批", "Review queue"], health: ["健康检查", "Health"],
    handoff: ["交接包", "Handoff"], search: ["搜索", "Search"],
    private: ["私有", "Private"], project: ["项目内", "Project"],
    public: ["公开摘要", "Public summary"], shared: ["指定共享", "Shared"],
    verified: ["已核实", "Verified"], inferred: ["推断", "Inferred"], pending: ["待核实", "Pending"],
    superseded: ["已替代", "Superseded"], expired: ["已过期", "Expired"],
    progress: ["状态", "Progress"], rule: ["规则", "Rules"], decision: ["决策", "Decisions"],
    todo: ["待办", "Tasks"], lesson: ["经验", "Lessons"], fact: ["事实", "Facts"], risk: ["风险", "Risks"],
    fresh: ["新鲜", "Fresh"], stale: ["已过期", "Stale"], unknown: ["暂无数据", "No data"],
    inconsistent: ["批次不一致", "Mixed batch"], future: ["时间异常", "Future date"],
    missing: ["批次缺失", "Missing batch"], ok: ["一致", "Consistent"], not_checked: ["未检查", "Not checked"],
    conflict: ["内容冲突", "Conflict"], scan: ["疑似密钥", "Possible credential"],
    add: ["新增", "Add"], modify: ["修改", "Modify"], deprecate: ["废弃", "Retire"],
    recorded: ["记录", "Recorded"], revised: ["更新", "Revised"], retired: ["已废弃", "Retired"],
  };
  const label = key => t(...words[key]);

  // Memory fields are always appended as text nodes.
  function el(tag, cls, ...children) {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    node.append(...children.filter(c => c !== null && c !== false && c !== undefined));
    return node;
  }
  const span = (cls, ...children) => el("span", cls, ...children);
  const text = (value, cls = "") => el("bdi", cls, value);
  function link(hash, cls, ...content) {
    const a = el("a", cls, ...content);
    a.href = "#" + hash;
    return a;
  }
  function button(cls, name, handler, ...content) {
    const b = el("button", cls, ...content);
    b.type = "button";
    if (name) {
      b.setAttribute("aria-label", name);
      b.title = name;
    }
    if (handler) b.addEventListener("click", handler);
    return b;
  }

  const paths = {
    overview: "M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z",
    changes: "M3 11a9 9 0 1 1 2.6 7.4M3 4v7h6M12 7v5l3 2",
    review: "M5 4h14l3 11v5H2v-5zM2 14h6l2 3h4l2-3h6M9 9l2 2 4-4",
    health: "M2 12h5l3-8 4 16 3-8h5",
    handoff: "M3 4h7l2 2h9v6M3 4v15h9M3 9h18M13 17h9m-4-4 4 4-4 4",
    search: "M18 10.5a7.5 7.5 0 1 1-15 0 7.5 7.5 0 1 1 15 0ZM16 16l5 5",
    lock: "M5 10h14v11H5zM8 10V7a4 4 0 0 1 8 0v3m-4 5v2",
    public: "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0ZM3 12h18M12 3q-8 9 0 18 8-9 0-18",
    shared: "M3 21v-2a5 5 0 0 1 5-5h3a5 5 0 0 1 5 5v2M13 7a3.5 3.5 0 1 1-7 0 3.5 3.5 0 0 1 7 0ZM17 4q6 3 0 6m1 5q4 1 4 6",
    task: "M20 11v9H4V4h11M8 10l4 4L21 4",
    risk: "M10.4 4.1a1.9 1.9 0 0 1 3.2 0l8 14A1.9 1.9 0 0 1 20 21H4a1.9 1.9 0 0 1-1.6-2.9ZM12 10v4m0 3h.01",
    time: "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0ZM12 6v6l4 2",
    refresh: "M21 4v6h-6M3 20v-6h6M4 9a8.5 8.5 0 0 1 16.5 1M20 15a8.5 8.5 0 0 1-16.5-1",
    arrow: "M5 12h14m-6-6 6 6-6 6",
    next: "M9 5l7 7-7 7",
    copy: "M8 8h12v13H8zM15 5V3H3v13h2",
    check: "M4 12l5 5L20 6",
    shield: "M12 3L4 6v6c0 5 5 8 8 10 3-2 8-5 8-10V6zM8.5 12l2.5 2.5 4.5-5",
    language: "M2 5h12M8 3v2m3 0Q10 14 3 17M5 8q1 4 6 7m1 6 5-13 5 13m-8-4h6",
    layers: "M2 7l10-5 10 5-10 5zM2 12l10 5 10-5M2 17l10 5 10-5",
    box: "M12 2 3 7v10l9 5 9-5V7zM3 7l9 5 9-5m-9 5v10",
    code: "m7 7-5 5 5 5m10-10 5 5-5 5M14 4l-4 16",
    film: "M3 5l16-3 1 5-16 3zM4 10h16v11H4zM8 4l4 4m2-5 4 4",
    dial: "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0ZM12 12l4-4M12 5v1M5 12h1m12 0h1M8 8l-1-1",
    terminal: "M4 6l6 6-6 6m9 0h7",
    menu: "M3 5h18M3 12h18M3 19h18",
    close: "m5 5 14 14M19 5 5 19",
    computer: "M3 4h18v13H3zM8 21h8m-4-4v4",
    file: "M5 2h9l5 5v15H5zM14 2v6h5M9 12h6m-6 4h5",
    chart: "M4 20v-6m8 6V4m8 16V9",
    folder: "M3 5h7l2 2h9v12H3z",
  };
  function svg(type, attrs) {
    const node = document.createElementNS("http://www.w3.org/2000/svg", type);
    for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
    return node;
  }
  function icon(key) {
    const s = svg("svg", {class: "icon", viewBox: "0 0 24 24", "aria-hidden": "true"});
    s.append(svg("path", {d: paths[key]}));
    return s;
  }
  function logo() {
    const mark = svg("svg", {viewBox: "0 0 40 40", class: "brandmark", "aria-hidden": "true"});
    for (const [d, color] of [
      ["M4 8v17l9 6 16-10V9", "#67e6d4"],
      ["M11 9v12l16 10 9-6V8", "#869aff"],
      ["M4 8l9-5 14 9 9-4M4 8l9 5 14-10 9 5", "#9cbcff"],
    ]) mark.append(svg("path", {d, stroke: color}));
    return mark;
  }
  function contours() {
    const shape = svg("svg", {class: "contours", viewBox: "0 0 180 92", "aria-hidden": "true"});
    for (let i = 0; i < 14; i++) {
      const d = "M0 " + (8 + i * 4) + " C70 " + (140 - i * 7) + " 84 " +
        (-64 + i * 8) + " 190 " + (10 + i * 4);
      shape.append(svg("path", {d}));
    }
    return shape;
  }

  const palette = p => "tone-" + data.projects.indexOf(p) % 5;
  const projectName = p => data.scope === "public"
    ? t("项目摘要 ", "Project summary ") + (data.projects.indexOf(p) + 1) : p.name;
  const projectLink = p => "project/" + data.projects.indexOf(p);
  const rowLink = row => projectLink(projects.get(row.project_id)) + "/" + data.items.indexOf(row);
  const historyTag = () => span("badge muted", t("历史", "History"));
  function visibility(key) {
    const symbol = {project: "folder", public: "public", private: "lock", shared: "shared"};
    return span("visibility", icon(symbol[key]), label(key));
  }
  function status(row) {
    const badge = span("badge " + row.status, label(row.status));
    badge.title = row.status;
    return badge;
  }
  function freshness(p) {
    const value = p.freshness === "fresh" && Date.parse(p.fresh_until) <= Date.now()
      ? "stale" : p.freshness;
    const badge = span("badge freshness " + value, span("dot"), label(value));
    if (p.as_of !== "unknown") badge.title = t("最近更新 ", "Last updated ") + time(p.as_of).title;
    return badge;
  }
  function time(stamp, compact = false) {
    const d = new Date(stamp);
    const pad = n => String(n).padStart(2, "0");
    const day = pad(d.getMonth() + 1) + "/" + pad(d.getDate());
    const clock = pad(d.getHours()) + ":" + pad(d.getMinutes());
    const node = el("time", "", compact ? clock : day + " " + clock);
    node.dateTime = stamp;
    node.title = d.toLocaleString(english ? "en" : "zh-CN") + " · " + stamp;
    return node;
  }
  function projectLabel(p) {
    return span("project-label " + palette(p), span("dot"), text(projectName(p).split(" · ")[0]));
  }
  function sectionTitle(title, route, suffix, action = t("查看全部", "View all")) {
    return el("div", "section-title", el("h2", "", title, suffix),
      route && link(route, "more", action, icon("arrow")));
  }
  function empty(title, note) {
    return el("div", "empty", icon("layers"), el("strong", "", title), note && el("p", "", note));
  }
  function headline(title, sub, action) {
    return el("div", "headline", el("div", "", el("h1", "", title), sub && el("p", "", sub)), action);
  }
  function announce(message) {
    const feedback = byId("feedback");
    clearTimeout(feedbackTimer);
    feedback.textContent = feedback.textContent === message ? message + "\u00a0" : message;
    feedbackTimer = setTimeout(() => { feedback.textContent = ""; }, 3500);
  }

  function navigation() {
    const rail = byId("rail");
    byId("shade").setAttribute("aria-label", t("关闭导航", "Close navigation"));
    const nav = el("nav", "navigation");
    nav.setAttribute("aria-label", t("主导航", "Navigation"));
    const routes = ["overview", "changes", "review", "health", "handoff"];
    if (!owner) routes.splice(routes.indexOf("review"), 1);
    nav.append(el("h2", "rail-label", t("工作区", "Workspace")));
    for (const route of routes) {
      const count = route === "review" ? data.proposals.length :
        route === "health" ? data.health.issues.length : 0;
      nav.append(link(route, "nav-link", icon(route), label(route),
        count > 0 && span("counter " + route, count)));
    }
    if (data.projects.length) {
      nav.append(el("h2", "rail-label projects-label", t("项目", "Projects"),
        span("rail-total", data.projects.length)));
      for (const p of data.projects) {
        const a = link(projectLink(p), "nav-link project-nav", projectLabel(p));
        a.title = projectName(p);
        nav.append(a);
      }
    }
    const mode = el("div", "rail-foot", icon(offline ? "file" : "computer"),
      el("div", "", el("strong", "", offline ? t("离线快照", "Offline snapshot") :
        t("仅本机", "Local only")), el("small", "", t("只读模式", "Read-only"))), span("dot"));
    rail.replaceChildren(link("overview", "brand", logo(), "UniMM"), nav, mode,
      button("close-menu icon-btn", t("关闭导航", "Close navigation"), () => toggleMenu(false), icon("close")));
  }

  function toolbar() {
    const top = byId("top");
    byId("skip").textContent = t("跳到主要内容", "Skip to content");
    const input = el("input");
    input.id = "query";
    input.type = "search";
    input.autocomplete = "off";
    input.setAttribute("autocorrect", "off");
    input.autocapitalize = "none";
    input.spellcheck = false;
    input.maxLength = 2048;
    input.placeholder = t("搜索所有项目的记忆…", "Search memories across projects…");
    input.value = query;
    const name = el("label", "search-label", icon("search"),
      span("sr", t("搜索项目记忆", "Search project memories")));
    name.htmlFor = input.id;
    const search = el("search", "search-box", name, input, el("kbd", "", "/"));
    search.setAttribute("role", "search");
    input.addEventListener("input", e => { if (!e.isComposing) searchInput(); });
    input.addEventListener("compositionend", searchInput);
    input.addEventListener("keydown", e => {
      if (e.isComposing) return;
      if (e.key === "Enter" && query.trim()) {
        e.preventDefault();
        if (location.hash !== "#search") location.hash = "#search";
        else page.querySelector(".results .record-link")?.focus();
      }
      if (e.key === "Escape") {
        e.preventDefault();
        input.value = query = "";
        if (location.hash === "#search") location.hash = "#overview";
        else input.blur();
      }
    });
    const tools = el("div", "tools", span("scope", icon(owner ? "lock" : data.visibility),
      span("wide", owner ? t("负责人视图", "Owner view") :
        data.scope === "public" ? t("公开预览", "Public preview") : t("共享预览", "Shared preview")),
      span("narrow", owner ? t("负责人", "Owner") :
        data.scope === "public" ? t("公开", "Public") : t("共享", "Shared"))),
      button("language", null, () => {
        english = !english;
        document.documentElement.lang = english ? "en" : "zh-CN";
        shell();
        route(false);
        document.querySelector(".language").focus();
      }, icon("language"), t("EN", "中文")));
    if (!offline) tools.append(button("icon-btn", t("重新读取本地数据", "Reload local data"),
      () => location.reload(), icon("refresh")));
    const menu = button("mobile-menu icon-btn", t("切换导航", "Toggle navigation"), () => {
      toggleMenu(!document.body.classList.contains("menu-open"));
    }, icon("menu"));
    menu.setAttribute("aria-controls", "rail");
    menu.setAttribute("aria-expanded", "false");
    top.replaceChildren(menu, link("overview", "mobile-brand", logo(), "UniMM"), search, tools);
  }

  function toggleMenu(open) {
    document.body.classList.toggle("menu-open", open);
    const menu = document.querySelector(".mobile-menu");
    menu.setAttribute("aria-expanded", String(open));
    document.querySelector(".workspace").inert = open;
    byId("skip").inert = open;
    if (open) byId("rail").querySelector(".nav-link").focus();
    else if (menu.offsetWidth) menu.focus({preventScroll: true});
  }
  function shell() {
    navigation();
    toolbar();
    const warning = byId("privacy-warning");
    if (warning) warning.replaceChildren(icon("lock"), t(
      "此快照含私有内容，仅限负责人查看，请勿外发。",
      "Private content. Keep this snapshot with the space owner."));
  }

  function summaryField(title, row) {
    return el("div", "card-field",
      span("field-title", title, row && row.status !== "verified" && status(row)),
      row ? text(data.scope === "public" ? row.content : row.title, "field-value") :
        span("field-value dim", t("暂无记录", "No record")));
  }
  function card(p) {
    const [shortName, ...subtitle] = projectName(p).split(" · ");
    const fallback = !p.latest && p.recent && p.recent !== p.next;
    const symbol = owner ? ["code", "film", "dial", "layers", "box"][data.projects.indexOf(p) % 5] : "layers";
    return el("article", "project-card " + palette(p), contours(),
      el("div", "card-head", span("project-icon", icon(symbol)),
        el("div", "card-title", el("h2", "", link(projectLink(p), "stretch", text(shortName))),
          subtitle.length > 0 && text(subtitle.join(" · "), "subtitle")), freshness(p)),
      el("div", "card-info", fallback
        ? summaryField(t("最近记录", "Latest record"), items.get(p.recent))
        : summaryField(t("当前状态", "Current status"), items.get(p.latest)),
        summaryField(t("下一步", "Next step"), items.get(p.next))),
      el("footer", "card-foot", visibility(p.visibility),
        span("", icon("task"), label("todo"), el("strong", "", p.todos)),
        span(p.alerts ? "warn-count" : "", icon("risk"), t("告警", "Alerts"), el("strong", "", p.alerts)),
        icon("arrow")));
  }

  function rowFor(event) {
    return items.get(event.after || event.before);
  }
  function activity(event) {
    const row = rowFor(event);
    const project = projects.get(row.project_id);
    return link(rowLink(row), "activity",
      span("activity-clock", time(event.at, true)), projectLabel(project),
      el("div", "activity-text", historical(row) ? historyTag() : row.status !== "verified" && status(row),
        text(data.scope === "public" ? row.content : row.title)),
      span("kind", label(row.type)));
  }
  function focusList() {
    const list = el("div", "attention");
    const issue = data.health.issues.length;
    if (issue) list.append(link("health", "attention-row", span("attention-icon warning", icon("health")),
      el("div", "", el("strong", "", t("检查数据健康", "Check data health")),
        el("small", "", t("诊断问题", "Diagnostic issues") + " · " + issue)), icon("next")));
    for (const proposal of data.proposals.slice(0, 2)) {
      list.append(link("review/" + data.proposals.indexOf(proposal), "attention-row",
        span("attention-icon", icon("review")), el("div", "",
          text((proposal.new || proposal.original).title, "attention-title"),
          el("small", "", projectLabel(projects.get(proposal.project_id)), " · ",
            proposal.status === "approved" ? t("待应用", "Awaiting apply") : t("待审批", "Needs review"))),
        icon("next")));
    }
    for (const row of risks.slice(0, 3)) {
      list.append(link(rowLink(row), "attention-row", span("attention-icon warning", icon("risk")),
        el("div", "", text(row.title, "attention-title"), el("small", "",
          projectLabel(projects.get(row.project_id)), " · ",
          row.status === "expired" ? label("expired") : label("risk"))), icon("next")));
    }
    return list.childElementCount ? list : empty(t("暂时没有需要处理的事项", "Nothing needs attention"));
  }
  function overview() {
    const count = (n, cn, en) => span("stat", el("strong", "", n), t(cn, n === 1 ? en : en + "s"));
    const metrics = span("metrics", count(data.projects.length, "个项目", "project"),
      count(current.length, "条现行记忆", "current record"),
      count(current.filter(r => r.type === "todo").length, "项待办", "task"),
      count(risks.length, "条告警", "alert"));
    const grid = el("div", "card-grid", ...data.projects.map(card));
    const recent = el("section", "panel activity-panel",
      sectionTitle(t("最近变化", "Recent changes"), "changes", span("period", "24h")),
      data.changes.length ? el("div", "activity-list", ...data.changes.slice(0, 6).map(activity)) :
        empty(t("近 24 小时没有变化", "No changes in the past 24 hours")));
    const hasQueue = owner && data.proposals.length;
    const attention = el("section", "panel focus-panel",
      sectionTitle(t("需要处理", "Needs attention"), hasQueue ? "review" : "health", null,
        hasQueue ? t("审批队列", "Review queue") : label("health")),
      focusList());
    return [headline(label("overview"), metrics,
      span("stamp", icon("time"), span("wide", t("生成于", "Generated")), time(data.at))),
      data.projects.length ? grid : empty(t("没有可见项目", "No visible projects"),
        owner ? t("在命令行创建项目后重新加载。", "Create a project in the CLI, then reload.") :
          t("当前预览范围没有可见记录。", "There are no records in this preview.")),
      el("div", "lower-grid", recent, attention)];
  }

  function selector(selected, all, change) {
    const select = el("select", "picker");
    select.setAttribute("aria-label", t("选择项目", "Select project"));
    if (all) select.add(new Option(t("全部项目", "All projects"), ""));
    for (const p of data.projects) select.add(new Option(projectName(p), p.id));
    select.value = selected;
    select.addEventListener("change", () => change(select.value));
    return select;
  }
  function projectPicker(p, path) {
    return selector(p.id, false, id => {
      location.hash = path + "/" + data.projects.indexOf(projects.get(id));
    });
  }
  function sourceLine(source, at) {
    return el("div", "source-line", span("", icon("terminal"), text(source.tool)),
      span("", icon("time"), time(at)), span("evidence", el("strong", "", t("证据", "Evidence")),
        text(source.evidence)));
  }
  function record(row, result = false) {
    const node = el("article", "record" + (historical(row) ? " historical" : ""),
      el("div", "record-head", el("h3", "", result
        ? link(rowLink(row), "record-link", text(row.title), icon("arrow")) : text(row.title)),
      historical(row) && historyTag(), status(row), visibility(row.visibility)),
      result && el("div", "record-context", projectLabel(projects.get(row.project_id)), label(row.type)),
      el("p", "record-content", text(row.content)), sourceLine(row.source, row.updated_at));
    node.id = "record-" + data.items.indexOf(row);
    return node;
  }
  function details(p, target) {
    const selected = data.items[target];
    const rows = data.items.filter(r => r.project_id === p.id);
    const past = rows.filter(historical);
    const active = rows.filter(r => !historical(r));
    const latest = items.get(p.latest);
    const typeList = ["rule", "decision", "progress", "todo", "lesson", "fact", "risk"];
    const blocks = [];
    const filters = el("div", "filters");
    const panel = el("div", "groups");
    function showType() {
      const shown = blocks.filter(b => !category || category === b.type);
      panel.replaceChildren(...shown.map(b => b.node));
      for (const b of filters.children) b.setAttribute("aria-pressed", String(b.value === category));
    }
    function addFilter(value, title, count) {
      const choice = button("filter", null, () => { category = value; showType(); },
        title, span("", count));
      choice.value = value;
      filters.append(choice);
    }
    addFilter("", t("全部现行", "All current"), active.length);
    for (const type of typeList) {
      const group = active.filter(r => r.type === type);
      if (!group.length) continue;
      addFilter(type, label(type), group.length);
      blocks.push({type, node: el("section", "panel group", sectionTitle(label(type)),
        ...group.map(r => record(r)))});
    }
    if (!active.length) {
      blocks.push({type: "", node: empty(t("没有现行记忆", "No current records"))});
    }
    showType();
    const legacy = el("details", "panel history",
      el("summary", "", t("历史记录", "History") + " (" + past.length + ")",
        span("dim", t("不作为当前事实", "Not current facts"))), ...past.map(r => record(r)));
    legacy.open = past.includes(selected);
    return [
      link("overview", "back", "← ", label("overview")),
      headline(text(projectName(p)), span("inline", visibility(p.visibility), freshness(p),
        t(p.count + " 条现行记忆", p.count === 1 ? "1 current record" : p.count + " current records")),
        el("div", "inline", projectPicker(p, "project"),
          link("handoff/" + data.projects.indexOf(p), "action", icon("handoff"), label("handoff")))),
      el("section", "panel current-status " + palette(p), span("project-icon", icon("chart")),
        el("div", "", el("h2", "", t("最新状态", "Latest status"), latest && status(latest)),
          latest ? text(latest.title) : t("暂无记录", "No progress recorded"),
          latest && latest.title !== latest.content && el("p", "record-content", text(latest.content))),
        latest && time(latest.updated_at)),
      filters, panel, past.length && legacy
    ].filter(Boolean);
  }

  function comparison(left, right, leftLabel, rightLabel) {
    function column(row, title, side) {
      return el("div", "diff " + side, el("div", "diff-label", title,
        row && span("kind", label(row.type)), row && row.status && historical(row) && historyTag(),
        row && row.status && status(row)),
        row ? el("h3", "", text(row.title)) : span("dim", t("无", "None")),
        row && el("p", "", text(row.content)),
        row && row.tags.length > 0 && span("tags", ...row.tags.map(tag => text("#" + tag))));
    }
    return el("div", "compare", column(left, leftLabel, "before"), column(right, rightLabel, "after"));
  }
  function changes() {
    const list = el("div", "timeline");
    const heading = t("最近 24 小时", "Last 24 hours");
    const draw = () => {
      const events = data.changes.filter(e => !filter || rowFor(e).project_id === filter);
      const blocks = events.map(event => {
        const before = items.get(event.before);
        const after = items.get(event.after);
        const row = after || before;
        const p = projects.get(row.project_id);
        return el("article", "event panel",
          el("div", "event-head", time(event.at), projectLabel(p), span("kind", label(event.kind)),
            historical(row) && historyTag(), visibility(row.visibility)),
          before && after ? comparison(before, after, t("原文", "Before"), t("更新后", "After")) :
            el("div", "event-body", el("h2", "",
              link(rowLink(row), "record-link", text(row.title), icon("arrow")), status(row)),
              el("p", "", text(row.content))),
          sourceLine(row.source, event.at));
      });
      list.replaceChildren(...(blocks.length ? blocks : [empty(t("该时段没有变化", "No changes in this period"))]));
    };
    draw();
    return [headline(label("changes"), heading + t(" · 历史版本不代表当前状态", " · History is not current"),
      selector(filter, true, id => { filter = id; draw(); })), list];
  }

  // Copy is the only interaction with the clipboard. A denied write leaves
  // a selection the reader can copy manually in a local file or browser.
  function copyButton(target, name, cls = "action") {
    const b = button(cls, null, async () => {
      try {
        await navigator.clipboard.writeText(target.textContent);
        b.replaceChildren(icon("check"), t("已复制", "Copied"));
        announce(t("已复制到剪贴板", "Copied to clipboard"));
        clearTimeout(b.resetCopy);
        b.resetCopy = setTimeout(() => b.replaceChildren(icon("copy"), name), 2000);
      } catch {
        const range = document.createRange();
        range.selectNodeContents(target);
        const selection = window.getSelection();
        selection.removeAllRanges();
        selection.addRange(range);
        announce(t("已选中文本，请手动复制。", "Text selected. Copy it manually."));
      }
    }, icon("copy"), name);
    return b;
  }
  function proposalCard(row) {
    const command = el("code", "", row.command);
    const approved = row.status === "approved";
    const article = el("article", "panel proposal",
      el("div", "event-head", projectLabel(projects.get(row.project_id)), time(row.updated_at),
        span("kind", label(row.operation)), span("badge pending", approved
          ? t("已批准 · 待应用", "Approved · not applied") : t("待审批", "Needs review"))),
      el("div", "record-context", span("", t("提交者 ", "Submitted by "), text(row.source.actor)),
        row.target_id && span("", t("目标 ", "Target "), text(row.target_id)),
        row.conflict && text(row.id)),
      comparison(row.original, row.new, t("原文", "Original"), t("提议的新文", "Proposed")),
      el("p", "reason", el("strong", "", t("理由", "Reason")), text(row.reason)),
      sourceLine(row.source, row.created_at),
      row.conflict && el("p", "warn-line", t("目标已变化或过期，无法继续审批或应用。请在命令行重新核对。",
        "Target changed or expired. Approval and application are blocked. Review in the CLI.")),
      approved && el("p", "hint", row.verify ? t("批准时已核实证据。", "Verified at approval.") :
        t("普通批准，未确认事实。", "Approved without verification.")),
      row.command && el("div", "command-line", icon("terminal"), command,
        copyButton(command, t("复制命令", "Copy command"), "soft-btn")));
    article.id = "proposal-" + data.proposals.indexOf(row);
    return article;
  }
  function review() {
    const queue = data.proposals;
    return [headline(t("待审批队列", "Review queue"),
      t("仅供查看。复制命令后，请在终端中核对目标再执行。",
        "Read-only. Check the target in your terminal before running a copied command.")),
      el("div", "instructions", icon("terminal"), el("p", "",
        t("命令中的 . 表示空间目录。从源码仓库运行时，请把 . 换成对应空间的路径。普通批准不会核实内容，也不会自动应用。",
          "The dot means the space directory. From a checkout, replace it with the space path. Approval alone does not verify or apply a change."))),
      queue.length ? el("div", "stack", ...queue.map(proposalCard))
        : empty(t("没有待处理的提案", "No open proposals"),
          t("新提案和已批准但尚未应用的提案会出现在这里。", "Pending and approved changes awaiting application appear here."))];
  }

  function health() {
    const h = data.health;
    const count = kind => h.issues.filter(i => i.kind === kind).length;
    const tile = (title, value, state, symbol) => el("div", "panel check-tile " + state,
      span("", icon(symbol), title), el("strong", "", value));
    const tiles = el("div", "checks",
      tile(t("过期条目", "Expired records"), count("expired"), count("expired") ? "warning" : "", "time"),
      tile(t("冲突", "Conflicts"), count("conflict"), count("conflict") ? "danger" : "", "risk"),
      tile(t("视图批次", "View batch"), label(h.batch),
        h.batch === "inconsistent" ? "danger" : h.batch === "ok" ? "good" :
          h.batch === "not_checked" ? "" : "warning", "layers"),
      tile(t("密钥扫描", "Credential scan"), h.scan === "pass" ? t("未命中", "No matches") :
        t("已拦截", "Blocked"), h.scan === "pass" ? "good" : "danger", "shield"));
    const diagnostics = el("section", "panel diagnostics", sectionTitle(t("诊断结果", "Diagnostics")));
    if (!h.issues.length) diagnostics.append(el("p", "ok-line", icon("check"),
      t("当前检查范围内未发现异常。", "No issues detected in the checks run.")));
    for (const issue of h.issues) {
      const p = projects.get(issue.project_id);
      const ref = items.get(issue.id);
      const name = issue.kind === "stale" ? (issue.file
        ? t("视图需要刷新", "Views need refreshing") : t("证据已陈旧", "Stale evidence"))
        : label(issue.kind);
      const proposal = data.proposals.findIndex(r => r.id === issue.id && r.conflict);
      let detail;
      if (proposal >= 0) detail = link("review/" + proposal, "record-link", label("review"), icon("arrow"));
      else if (ref) detail = link(rowLink(ref), "record-link", text(ref.title), icon("arrow"));
      else if (p && issue.kind === "stale" && !issue.file) {
        detail = span("", t("最近更新 ", "Last updated "), time(p.as_of));
      } else detail = text(issue.id || issue.file || t("本地视图", "Local views"));
      diagnostics.append(el("div", "issue", span("badge " + issue.kind, name), p && projectLabel(p), detail));
    }
    const riskPanel = el("section", "panel risk-list", sectionTitle(t("项目告警", "Project alerts"),
      null, span("period", risks.length)), ...risks.map(r => record(r, true)));
    return [headline(label("health"), owner ?
      t("来自本地 doctor 检查，未修改任何文件。", "Local doctor checks. No files were changed.") :
      t("仅检查当前范围的可见记录，不读取本地视图批次。", "Visible records only. The local view batch was not read.")),
      tiles, diagnostics, risks.length && riskPanel, el("p", "hint",
        t("扫描按已知模式检查，无法保证没有敏感信息。外发前请逐条复核。",
          "Pattern checks can miss sensitive information. Review every record before sharing."))].filter(Boolean);
  }

  function handoff(p) {
    if (!p) return [headline(label("handoff")), empty(t("没有可交接的项目", "No project to hand off"))];
    // Keep the final line break inside the selection even if the browser
    // collapses trailing whitespace at the end of a block.
    const content = span("", p.handoff);
    const markdown = el("pre", "markdown", content, el("br"));
    markdown.tabIndex = 0;
    return [headline(t("交接包预览", "Handoff preview"),
      owner ? t("使用命令行交接范围，排除私有和指定共享条目。复制后请人工复核。",
        "Uses CLI handoff scope. Private and shared items are excluded. Review before sharing.") :
        t("仅含本次预览范围内的记录。请人工复核。", "Only records in this preview. Review before sharing."),
      projectPicker(p, "handoff")),
      el("section", "panel document", el("div", "section-title",
        el("h2", "", icon("file"), text(projectName(p))), copyButton(content, t("复制 Markdown", "Copy Markdown"))),
      markdown)];
  }

  function searchInput() {
    query = byId("query").value;
    if (location.hash !== "#search") {
      location.hash = "#search";
    } else if (byId("search-results")) {
      updateResults();
    }
  }
  function updateResults() {
    // These fields and their order are built by Projection.search_index().
    const needle = Array.from(query.trim(), ch => data.fold[ch] ?? ch.toLowerCase()).join("");
    const matches = [];
    if (needle) {
      for (const [key, fields] of data.index) {
        const row = items.get(key);
        if ((!filter || row.project_id === filter) && fields.some(value => value.includes(needle))) {
          matches.push(row);
        }
      }
    }
    const results = byId("search-results");
    byId("match-count").textContent = needle
      ? t("找到 " + matches.length + " 条现行记忆",
        matches.length === 1 ? "1 current record found" : matches.length + " current records found")
      : t("可搜索标题、正文、标签、来源和证据。", "Search titles, text, tags, sources and evidence.");
    if (!matches.length) {
      results.replaceChildren(empty(needle ? t("没有匹配的记忆", "No matching records") :
        t("输入关键词开始搜索", "Enter a search term")));
      return;
    }
    const list = el("div", "panel results");
    let offset = 0;
    function more() {
      list.append(...matches.slice(offset, offset + 40).map(row => record(row, true)));
      offset += 40;
      if (offset >= matches.length) next.hidden = true;
    }
    const next = button("soft-btn load-more", null, more, t("显示更多", "Show more"));
    more();
    results.replaceChildren(list, next);
  }
  function search() {
    const count = span();
    count.id = "match-count";
    count.setAttribute("role", "status");
    const list = el("div");
    list.id = "search-results";
    return [headline(label("search"), count,
      selector(filter, true, id => { filter = id; updateResults(); })), list];
  }

  function route(moveFocus = true) {
    const [section, arg, recordId] = location.hash.slice(1).split("/");
    const argIndex = /^\d+$/.test(arg) ? Number(arg) : 0;
    const p = data.projects[argIndex] || data.projects[0];
    let name = section;
    let nodes;
    let target;
    if (section === "project" && p) {
      nodes = details(p, recordId);
      if (/^\d+$/.test(recordId)) target = "record-" + recordId;
    } else if (section === "changes") nodes = changes();
    else if (section === "review" && owner) {
      nodes = review();
      if (arg) target = "proposal-" + argIndex;
    } else if (section === "health") nodes = health();
    else if (section === "handoff") nodes = handoff(p);
    else if (section === "search") nodes = search();
    else {
      name = "overview";
      nodes = overview();
    }
    if (!owner) {
      nodes.unshift(el("div", "preview-note", icon(data.visibility), data.scope === "public" ?
        t("公开预览 · 仅展示已核实的公开摘要，外发前须人工复核。", "Public preview · Verified summaries only. Review before sharing.") :
        span("", t("指定共享预览 · ", "Shared preview · "), text(data.scope.slice(7)),
          t(" · 仅含该接收者的记录，外发前须人工复核。", " · This recipient only. Review before sharing."))));
    }
    page.replaceChildren(...nodes);
    if (name === "search") updateResults();
    document.title = (name === "project" ? t("项目详情", "Project details") : label(name)) + " · UniMM";
    const active = name === "project" ? projectLink(p) : name;
    for (const a of document.querySelectorAll(".nav-link")) {
      if (a.hash === "#" + active) a.setAttribute("aria-current", "page");
      else a.removeAttribute("aria-current");
    }
    const selected = target && byId(target);
    if (selected) {
      selected.classList.add("target");
      selected.tabIndex = -1;
    }
    if (moveFocus) {
      if (name === "search") byId("query").focus({preventScroll: true});
      else (selected || page).focus({preventScroll: true});
      if (selected) selected.scrollIntoView({block: "center"});
      else window.scrollTo(0, 0);
    }
  }

  document.addEventListener("keydown", e => {
    if (e.isComposing || e.ctrlKey || e.metaKey || e.altKey) return;
    if (e.key === "/" && !e.target.matches("input,select,textarea")) {
      e.preventDefault();
      if (document.body.classList.contains("menu-open")) toggleMenu(false);
      if (query.trim() && location.hash !== "#search") location.hash = "#search";
      byId("query").focus();
    } else if (e.key === "Escape" && document.body.classList.contains("menu-open")) {
      toggleMenu(false);
    } else if (e.key === "Tab" && document.body.classList.contains("menu-open")) {
      const first = byId("rail").querySelector(".brand");
      const last = byId("rail").querySelector(".close-menu");
      if (e.target === (e.shiftKey ? first : last)) {
        e.preventDefault();
        (e.shiftKey ? last : first).focus();
      }
    }
  });
  byId("shade").addEventListener("click", () => toggleMenu(false));
  byId("rail").addEventListener("click", e => {
    if (document.body.classList.contains("menu-open") && e.target.closest("a")) toggleMenu(false);
  });
  window.matchMedia("(max-width: 67rem)").addEventListener("change", () => {
    if (document.body.classList.contains("menu-open")) toggleMenu(false);
  });
  byId("skip").addEventListener("click", e => {
    e.preventDefault();
    page.focus();
  });
  window.addEventListener("hashchange", () => {
    filter = category = "";
    if (document.body.classList.contains("menu-open")) toggleMenu(false);
    route();
  });
  shell();
  route(false);
})();
