// PhD Workbench KG viewer — D3 force-graph + lazy md preview.
// Loads from ../nodes.jsonl + ../edges.jsonl (or ../data/{nodes,edges}.jsonl when
// served from public/graph). Detects which set exists.

const TYPE_COLOR = {
  paper: "#74b9ff",
  concept: "#6c5ce7",
  project: "#00cec9",
  visualization: "#fdcb6e",
  "conversation-insight": "#fd79a8",
  person: "#a29bfe",
  dataset: "#e17055",
};

const state = {
  nodes: [],
  edges: [],
  filterType: new Set(),
  filterVis: new Set(),
  query: "",
  selectedId: null,
  focusedId: null,
  neighbors: new Map(),
};

function buildNeighborIndex() {
  const m = new Map();
  for (const n of state.nodes) m.set(n.id, new Set());
  for (const e of state.edges) {
    m.get(e.src)?.add(e.dst);
    m.get(e.dst)?.add(e.src);
  }
  state.neighbors = m;
}

async function fetchJsonl(path) {
  const res = await fetch(path);
  if (!res.ok) throw new Error(`fetch ${path} ${res.status}`);
  const text = await res.text();
  return text.split("\n").filter(Boolean).map((l) => JSON.parse(l));
}

async function loadData() {
  // Try dev path first, then public path.
  const candidates = [
    ["../nodes.jsonl", "../edges.jsonl"],
    ["../data/nodes.jsonl", "../data/edges.jsonl"],
  ];
  for (const [n, e] of candidates) {
    try {
      const nodes = await fetchJsonl(n);
      const edges = await fetchJsonl(e);
      return { nodes, edges, base: n.replace("nodes.jsonl", "") };
    } catch (_) {}
  }
  return { nodes: [], edges: [], base: "../" };
}

function buildFilters() {
  const types = [...new Set(state.nodes.map((n) => n.type))].sort();
  const tEl = document.getElementById("type-filters");
  tEl.innerHTML = types
    .map(
      (t) =>
        `<label><input type="checkbox" data-type="${t}" checked /> <span style="color:${
          TYPE_COLOR[t] || "#fff"
        }">●</span> ${t}</label>`
    )
    .join("");
  tEl.querySelectorAll("input").forEach((el) =>
    el.addEventListener("change", () => {
      state.filterType = new Set(
        [...tEl.querySelectorAll("input:checked")].map((i) => i.dataset.type)
      );
      render();
    })
  );
  state.filterType = new Set(types);

  const vEl = document.getElementById("vis-filters");
  vEl.innerHTML = ["private", "public"]
    .map((v) => `<label><input type="checkbox" data-vis="${v}" checked /> ${v}</label>`)
    .join("");
  vEl.querySelectorAll("input").forEach((el) =>
    el.addEventListener("change", () => {
      state.filterVis = new Set(
        [...vEl.querySelectorAll("input:checked")].map((i) => i.dataset.vis)
      );
      render();
    })
  );
  state.filterVis = new Set(["private", "public"]);
}

function matchesFilter(n) {
  if (!state.filterType.has(n.type)) return false;
  if (!state.filterVis.has(n.visibility || "private")) return false;
  if (!state.query) return true;
  const q = state.query.toLowerCase();
  return (
    n.title.toLowerCase().includes(q) ||
    n.id.toLowerCase().includes(q) ||
    (n.tags || []).join(" ").toLowerCase().includes(q)
  );
}

let simulation = null;
let nodeSel = null;
let linkSel = null;

function applyFocus() {
  if (!nodeSel || !linkSel) return;
  const id = state.focusedId;
  if (!id) {
    nodeSel.classed("dim", false).classed("selected", false);
    linkSel.classed("dim", false);
    return;
  }
  const nbrs = state.neighbors.get(id) || new Set();
  nodeSel
    .classed("selected", (d) => d.id === id)
    .classed("dim", (d) => d.id !== id && !nbrs.has(d.id));
  linkSel.classed("dim", (d) => {
    const s = typeof d.source === "object" ? d.source.id : d.source;
    const t = typeof d.target === "object" ? d.target.id : d.target;
    return s !== id && t !== id;
  });
}

function render() {
  const visibleNodes = state.nodes.filter(matchesFilter);
  const visibleIds = new Set(visibleNodes.map((n) => n.id));
  const visibleEdges = state.edges.filter(
    (e) => visibleIds.has(e.src) && visibleIds.has(e.dst)
  );
  document.getElementById("stats").textContent = `${visibleNodes.length} / ${state.nodes.length} nodes · ${visibleEdges.length} edges`;

  const canvas = document.getElementById("canvas");
  canvas.innerHTML = "";
  const w = canvas.clientWidth || 800;
  const h = canvas.clientHeight || 600;
  const svg = d3
    .select(canvas)
    .append("svg")
    .attr("viewBox", `0 0 ${w} ${h}`)
    .attr("preserveAspectRatio", "xMidYMid meet");

  const g = svg.append("g");
  svg.call(d3.zoom().on("zoom", (ev) => g.attr("transform", ev.transform)));
  svg.on("click", (ev) => {
    if (ev.target === svg.node()) {
      state.focusedId = null;
      applyFocus();
    }
  });

  const edgeData = visibleEdges.map((e) => ({ ...e, source: e.src, target: e.dst }));
  const nodeData = visibleNodes.map((n) => ({ ...n }));

  const radius = (d) => (d.type === "paper" ? 16 : 13);
  // approx label box (≈7.5px per char at 15px font) so collide also clears the text
  const labelW = (d) => Math.min(d.title.length, 26) * 7.5 + 14;

  simulation = d3
    .forceSimulation(nodeData)
    .force("link", d3.forceLink(edgeData).id((d) => d.id).distance(150).strength(0.4))
    .force("charge", d3.forceManyBody().strength(-1100))
    .force("center", d3.forceCenter(w / 2, h / 2))
    .force("x", d3.forceX(w / 2).strength(0.04))
    .force("y", d3.forceY(h / 2).strength(0.07))
    .force("collide", d3.forceCollide((d) => radius(d) + labelW(d) / 2 + 10));

  const link = g
    .append("g")
    .selectAll("line")
    .data(edgeData)
    .enter()
    .append("line")
    .attr("class", (d) => `edge ${d.kind}`)
    .attr("stroke-width", 1.2);

  const node = g
    .append("g")
    .selectAll("g")
    .data(nodeData)
    .enter()
    .append("g")
    .attr("class", "node")
    .call(
      d3
        .drag()
        .on("start", (ev, d) => {
          if (!ev.active) simulation.alphaTarget(0.3).restart();
          d.fx = d.x;
          d.fy = d.y;
        })
        .on("drag", (ev, d) => {
          d.fx = ev.x;
          d.fy = ev.y;
        })
        .on("end", (ev, d) => {
          if (!ev.active) simulation.alphaTarget(0);
          d.fx = null;
          d.fy = null;
        })
    )
    .on("click", (ev, d) => {
      ev.stopPropagation();
      openPreview(d);
    });

  nodeSel = node;
  linkSel = link;

  node
    .append("circle")
    .attr("r", radius)
    .attr("fill", (d) => TYPE_COLOR[d.type] || "#bbb");

  node
    .append("text")
    .attr("x", (d) => radius(d) + 6)
    .attr("y", 5)
    .text((d) => d.title.length > 26 ? d.title.slice(0, 25) + "…" : d.title);

  simulation.on("tick", () => {
    link
      .attr("x1", (d) => d.source.x)
      .attr("y1", (d) => d.source.y)
      .attr("x2", (d) => d.target.x)
      .attr("y2", (d) => d.target.y);
    node.attr("transform", (d) => `translate(${d.x},${d.y})`);
  });

  applyFocus();
}

async function openPreview(n) {
  state.selectedId = n.id;
  state.focusedId = n.id;
  applyFocus();
  const right = document.getElementById("sidebar-right");
  right.classList.remove("collapsed");
  document.body.classList.add("show-right");
  // viewer at /viewer/, server root = knowledge/ (or public/) → strip prefix, resolve from viewer dir
  const relMd = n.md.replace(/^knowledge\//, "");
  const isViz = n.type === "visualization";
  const target = document.getElementById("preview");
  target.innerHTML = `<h2>${escapeHtml(n.title)}</h2>`;

  const badges = [
    `<span class="badge" style="color:${TYPE_COLOR[n.type] || "#fff"};border-color:${
      TYPE_COLOR[n.type] || "#fff"
    }">${n.type}</span>`,
    `<span class="badge ${n.visibility === "public" ? "public" : ""}">${n.visibility || "private"}</span>`,
  ];
  if (n.type === "paper" && n.extra?.verified) {
    badges.push(
      `<span class="badge ${n.extra.verified.ok ? "ok" : "fail"}">${n.extra.verified.ok ? "verified" : "unverified"}</span>`
    );
  }
  const tags = (n.tags || []).map((t) => `<code>${escapeHtml(t)}</code>`).join(" ");

  const actions = [];
  if (isViz) {
    actions.push(`<a class="viz" href="../${relMd}" target="_blank">Open visualization ↗</a>`);
  }
  if (n.type === "paper" && n.extra?.deep_dive_path) {
    actions.push(
      `<a class="viz" href="../${n.extra.deep_dive_path.replace(/^knowledge\//, "")}" target="_blank">Open deep-dive ↗</a>`
    );
  }
  if (n.extra?.podcast?.audio_path) {
    const relAudio = n.extra.podcast.audio_path.replace(/^knowledge\//, "");
    actions.push(`<a class="viz" href="../${relAudio}" target="_blank">▶ Listen</a>`);
  }
  if (n.extra?.pdf_url) {
    actions.push(`<a href="${n.extra.pdf_url}" target="_blank">Open PDF</a>`);
  }
  if (window.WORKBENCH_ROOT) {
    actions.push(
      `<a href="vscode://file/${encodeURI(
        window.WORKBENCH_ROOT + n.md
      )}" target="_blank">Open in editor</a>`
    );
  }

  target.innerHTML += `
    <div class="meta">${badges.join(" ")} <span>${tags}</span> <span>· ${n.created || ""}</span></div>
    <div class="actions">${actions.join(" ")}</div>
    <div id="md-body">loading…</div>
  `;

  if (isViz) {
    // visualization md points at the HTML — embed it, don't run it through marked
    document.getElementById("md-body").innerHTML =
      `<iframe class="viz-frame" src="../${relMd}" loading="lazy"></iframe>`;
    return;
  }
  try {
    const res = await fetch(`../${relMd}`);
    if (!res.ok) throw new Error(`http ${res.status}`);
    const md = await res.text();
    document.getElementById("md-body").innerHTML = marked.parse(stripPrivate(md));
  } catch (e) {
    document.getElementById("md-body").innerHTML = `<em>could not load ${escapeHtml(n.md)}: ${e.message}</em>`;
  }
}

function stripPrivate(md) {
  return md.replace(/<!--\s*private\s*-->[\s\S]*?<!--\s*\/private\s*-->/g, "");
}

function escapeHtml(s) {
  return s.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

document.getElementById("close-right").addEventListener("click", () => {
  document.getElementById("sidebar-right").classList.add("collapsed");
  document.body.classList.remove("show-right");
  state.selectedId = null;
  state.focusedId = null;
  applyFocus();
});

document.getElementById("search").addEventListener("input", (ev) => {
  state.query = ev.target.value;
  render();
});

window.addEventListener("resize", () => render());

(async () => {
  const { nodes, edges } = await loadData();
  state.nodes = nodes;
  state.edges = edges;
  if (!nodes.length) {
    document.getElementById("canvas").innerHTML =
      `<div style="padding:32px;color:#8b93a7">No nodes yet. Use <code>/kg-add</code> or <code>/research</code> to populate.</div>`;
    document.getElementById("stats").textContent = "0 nodes";
    return;
  }
  buildNeighborIndex();
  buildFilters();
  render();
})();
