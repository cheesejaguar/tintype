// All data and report links live in the HTML tables. Enhance them in place.
(() => {
  const byId = id => document.getElementById(id);
  const controls = byId("controls");
  const intro = byId("intro-copy");
  const descriptions = {
    accuracy: intro.textContent,
    speed: "Compare three timed rounds on an Apple M6 with 2,000 photos per round.",
    models: "Explore detector variants, checkpoint sizes, licenses and support for offline use."
  };
  const views = [...controls.querySelectorAll("[data-view]")];
  const boards = [...document.querySelectorAll(".board")];
  const split = byId("split");
  const metric = byId("metric");
  const only = byId("only");
  const query = byId("query");
  const download = byId("download");
  const small = matchMedia("(max-width: 60rem)");
  const title = board => board.querySelector("h2").textContent;
  const params = new URLSearchParams(location.search);
  const value = cell => cell.textContent.trim();
  const measure = text => Number(text.replace(/[,%]/g, ""));
  const columnName = cell => cell.querySelector("button").textContent;
  const asc = label => ["Rank", "Detector", "False positives", "Median ms", "Scored",
    "Device", "Variant", "License", "Checkpoint (MB)", "Peak RAM (MB)"].includes(label) || label.startsWith("Round");
  const nameIndex = board => board.id === "models" ? 0 : 1;
  const names = new Intl.Collator("en", {numeric: true, sensitivity: "base"});
  let active, table, body, columns, sortIndex, ascending;

  for (const board of boards) {
    if (!["speed", "models"].includes(board.id)) split.add(new Option(title(board), board.id));
    const grid = board.querySelector("table");
    grid.setAttribute("aria-labelledby", board.id + "-title");
    grid.setAttribute("aria-describedby", "scale-note");
    const col = nameIndex(board);
    for (const row of grid.tBodies[0].rows) {
      row.dataset.scored = [...row.cells].some((cell, i) => i > col && value(cell) !== "-") ? "yes" : "no";
      for (const cell of row.cells) {
        if (value(cell) === "-") cell.setAttribute("aria-label", "Unavailable");
      }
    }
    for (const cell of grid.tHead.rows[0].cells) {
      const button = document.createElement("button");
      button.type = "button";
      button.textContent = cell.textContent;
      cell.replaceChildren(button);
      button.addEventListener("click", () => {
        sort(cell.cellIndex, cell.cellIndex === sortIndex ? !ascending : asc(button.textContent));
      });
    }
  }

  // On narrow screens a metric selector replaces horizontal scrolling.
  // Keep the detector and rank in view, and keep every column in the export.
  function resize() {
    const firstMetric = nameIndex(active) + 1;
    const show = Number(metric.value);
    for (const row of table.rows) {
      for (const cell of row.cells) {
        cell.hidden = small.matches && cell.cellIndex >= firstMetric && cell.cellIndex !== show;
      }
    }
    if (small.matches && sortIndex >= firstMetric && sortIndex !== show) {
      sort(show, asc(columnName(columns[show])));
    }
  }

  function sort(index, up) {
    sortIndex = index;
    ascending = up;
    for (const col of columns) col.removeAttribute("aria-sort");
    columns[index].setAttribute("aria-sort", up ? "ascending" : "descending");
    const byName = nameIndex(active);
    const rows = [...body.rows];
    rows.sort((a, b) => {
      const x = value(a.cells[index]);
      const y = value(b.cells[index]);
      if ((x === "-") !== (y === "-")) return x === "-" ? 1 : -1;
      const diff = measure(x) - measure(y);
      const order = Number.isNaN(diff) ? names.compare(x, y) : diff;
      return (up ? order : -order) || names.compare(value(a.cells[byName]), value(b.cells[byName]));
    });
    body.append(...rows);
    if (index > byName) metric.value = String(index);
    update();
  }

  function update() {
    const info = active.id === "models";
    const resultsOnly = !info && only.checked;
    const filter = query.value.trim().toLowerCase();
    let count = 0, tested = 0;
    for (const row of body.rows) {
      const measured = row.dataset.scored === "yes";
      const matches = value(row.cells[nameIndex(active)]).toLowerCase().includes(filter);
      row.hidden = !matches || (resultsOnly && !measured);
      if (!row.hidden) count++;
      if (measured) tested++;
    }
    const total = body.rows.length;
    const summary = info ? total + " detectors" : tested + " of " + total + " tested";
    byId("summary").textContent = summary + (filter || resultsOnly ? " · " + count + " shown" : "");
    byId("empty").hidden = count > 0;
    download.disabled = !count;
    const url = new URL(location.href);
    const view = split.hidden ? active.id : "accuracy";
    if (view === "accuracy") url.searchParams.delete("view");
    else url.searchParams.set("view", view);
    if (view === "accuracy" && split.value !== "open") url.searchParams.set("split", split.value);
    else url.searchParams.delete("split");
    if (url.href !== location.href && /^https?:$/.test(url.protocol)) history.replaceState(null, "", url);
  }

  function selectView(view) {
    intro.textContent = descriptions[view];
    for (const button of views) button.setAttribute("aria-pressed", String(button.dataset.view === view));
    split.hidden = view !== "accuracy";
    byId("only-label").hidden = view === "models";
    active = byId(split.hidden ? view : split.value);
    for (const board of boards) board.hidden = board !== active;
    table = active.querySelector("table");
    body = table.tBodies[0];
    columns = [...table.tHead.rows[0].cells];
    metric.replaceChildren();
    const name = nameIndex(active);
    for (const cell of columns.slice(name + 1)) {
      metric.add(new Option(columnName(cell), cell.cellIndex));
    }
    const start = view === "models" ? 0 : 2;
    sort(start, view !== "accuracy");
    resize();
  }

  for (const button of views) button.addEventListener("click", () => selectView(button.dataset.view));
  split.addEventListener("change", () => selectView("accuracy"));
  query.addEventListener("input", update);
  only.addEventListener("change", update);
  metric.addEventListener("change", () => {
    const i = Number(metric.value);
    sort(i, asc(columnName(columns[i])));
    resize();
  });
  small.addEventListener("change", resize);
  byId("reset").addEventListener("click", () => {
    query.value = "";
    only.checked = false;
    update();
    query.focus();
  });

  download.addEventListener("click", () => {
    const detail = active.id === "models";
    const context = detail ? ["Project"] : ["Test", "Report"];
    const reports = [...active.querySelectorAll(".scope a")].map(a => a.href);
    const csv = [[...columns.map(columnName), ...context]];
    for (const row of body.rows) {
      if (row.hidden) continue;
      const report = row.dataset.reports
        ? row.dataset.reports.split(" ").map(i => reports[Number(i)]).join(" ")
        : active.id === "speed" && row.dataset.scored === "no" ? "" : reports.join(" ");
      const source = detail ? [row.querySelector("a").href] : [title(active), report || "-"];
      csv.push([...Array.from(row.cells, value), ...source]);
    }
    const quote = text => '"' + text.replaceAll('"', '""') + '"';
    const content = csv.map(line => line.map(quote).join(",")).join("\r\n") + "\r\n";
    const url = URL.createObjectURL(new Blob([content], {type: "text/csv;charset=utf-8"}));
    const link = document.createElement("a");
    link.href = url;
    link.download = "tintype-" + active.id + ".csv";
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 30000);
  });

  const requested = params.get("split");
  if ([...split.options].some(o => o.value === requested)) split.value = requested;
  selectView(views.find(b => b.dataset.view === params.get("view"))?.dataset.view || "accuracy");
  controls.hidden = download.hidden = false;
  byId("boards").classList.add("enhanced");
})();
