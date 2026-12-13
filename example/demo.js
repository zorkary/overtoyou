"use strict";

const el = id => document.getElementById(id);
const node = (tag, text, className = "") => {
  const item = document.createElement(tag);
  item.textContent = text;
  item.className = className;
  return item;
};

const roster = [
  ["Astra", "Tile renderer"], ["Fable", "Visual review"],
  ["Neon", "Data pipeline"], ["Opus", "Interface"]
];

const initial = [
  {
    id: "AT-24", title: "Check label collisions", state: "Active",
    owner: "Astra", pending: "Fable", branch: "tiles/label-spacing",
    subject: "Waiting for Fable",
    body: "Spacing is patched. Check the dense street grid at zoom 14 before marking ready.",
    events: [["10:42", "Astra requested a handoff to Fable."],
      ["10:36", "Astra adjusted the minimum label gap."],
      ["10:12", "Astra claimed the task."]]
  },
  {
    id: "AT-23", title: "Rebuild the tile cache", state: "Blocked",
    owner: "Neon", branch: "data/cache-v2", subject: "Waiting for a new manifest",
    body: "Two tile checksums differ from the source index. Regenerate the manifest before resuming.",
    events: [["10:39", "Neon blocked the rebuild."],
      ["10:32", "Neon found two mismatched checksums."],
      ["09:54", "Neon claimed the task."]]
  },
  {
    id: "AT-22", title: "Polish map controls", state: "Ready",
    owner: "Opus", branch: "ui/map-controls", head: "de2a9bf",
    subject: "Ready for review",
    body: "Keyboard focus and touch targets pass the control checks. Review the pinned changes against the base.",
    events: [["10:34", "Opus marked the task ready at de2a9bf."],
      ["10:27", "Opus verified the keyboard focus order."],
      ["09:48", "Opus claimed the task."]]
  },
  {
    id: "AT-21", title: "Render terrain previews", state: "Active",
    owner: "Astra", branch: "tiles/terrain", subject: "Preview batch in progress",
    body: "Compare ridge shading across three zoom levels once the preview batch finishes.",
    events: [["10:40", "Astra started the terrain batch."],
      ["10:24", "Astra updated the shading curve."],
      ["09:41", "Astra claimed the task."]]
  }
];

let tasks, selected, agents, minute;
function record(task, text) {
  const time = ++minute;
  task.events.unshift([Math.floor(time / 60) + ":" + String(time % 60).padStart(2, "0"), text]);
}
function select(task, fromQueue = false) {
  selected = task;
  renderTasks();
  if (fromQueue || matchMedia("(max-width: 760px)").matches) {
    el("title").focus({preventScroll: true});
    el("details").scrollIntoView({block: "start"});
  } else {
    el("tasks").querySelector('[aria-pressed="true"]').focus({preventScroll: true});
  }
}

function renderTasks() {
  const pending = tasks.filter(t => t.pending).length;
  el("summary").textContent = tasks.length + " open" + (pending ? " / " + pending + (pending === 1 ? " handoff" : " handoffs") : "");
  el("tasks").replaceChildren(...tasks.map(task => {
    const button = node("button", "");
    button.setAttribute("aria-pressed", String(task === selected));
    button.setAttribute("aria-controls", "details");
    const meta = node("span", "", "line");
    meta.append(node("code", task.id), node("span", task.pending ? "Handoff" : task.state,
      "badge " + (task.pending ? "handoff" : task.state)));
    button.append(meta, node("strong", task.title),
      node("span", task.pending ? task.owner + " → " + task.pending : task.owner));
    button.onclick = () => select(task);
    return button;
  }));
  const t = selected;
  el("number").textContent = t.id;
  el("state").className = "badge " + t.state;
  el("state").textContent = t.state;
  for (const key of ["title", "owner", "branch", "subject", "body"]) {
    el(key).textContent = t[key];
  }
  el("base").textContent = "71bf230";
  el("headLabel").hidden = el("head").parentNode.hidden = !t.head;
  el("head").textContent = t.head || "";
  el("note").className = t.state;
  el("withdraw").hidden = el("accept").hidden = !t.pending;
  el("accept").textContent = t.pending ? "Accept handoff as " + t.pending : "";
  el("transfer").hidden = !!t.pending;
  const previous = el("recipient").value;
  const options = agents.filter(([name]) => name !== t.owner);
  el("recipient").replaceChildren(...options.map(([name]) => new Option(name, name)));
  if (options.some(([name]) => name === previous)) el("recipient").value = previous;
  el("activity").replaceChildren(...t.events.map(([time, event]) => {
    const row = node("li", "");
    row.append(node("code", time), node("span", event));
    return row;
  }));
}

function renderAgents() {
  el("count").textContent = agents.length;
  el("agents").replaceChildren(...agents.map(([name, role]) => {
    const row = node("li", "", "line");
    const owned = tasks.filter(t => t.owner === name).length;
    const status = tasks.some(t => t.pending === name) ? "Handoff waiting" :
      owned ? owned + (owned === 1 ? " task" : " tasks") : "No tasks";
    row.append(node("b", name.slice(0, 2), "avatar"), node("strong", name),
      node("span", role, "role"), node("span", status, "right"));
    return row;
  }));
}

function reset() {
  tasks = structuredClone(initial);
  selected = tasks[0];
  agents = [...roster];
  minute = 10 * 60 + 42;
  el("recipient").replaceChildren();
  setRegister(false);
  renderTasks();
  renderAgents();
}

el("reset").onclick = () => {
  reset();
  el("notice").textContent = "Demo reset.";
};
function setRegister(open) {
  el("register").hidden = !open;
  el("add").setAttribute("aria-expanded", String(open));
  el("add").textContent = open ? "Cancel" : "+ Add agent";
  el("agent-error").textContent = "";
  el("agent").value = "";
  if (open) el("agent").focus();
}
el("add").onclick = () => setRegister(el("register").hidden);
el("register").onsubmit = event => {
  event.preventDefault();
  const name = el("agent").value.trim();
  if (!/^[a-z0-9][a-z0-9._-]{0,63}$/.test(name) || agents.some(([id]) => id.toLowerCase() === name)) {
    el("agent-error").textContent = "Use a unique lowercase name, starting with a letter or digit. Dots, underscores and hyphens are allowed.";
    el("agent").focus();
    return;
  }
  agents.push([name, "Contributor"]);
  setRegister(false);
  renderTasks();
  el("recipient").value = name;
  renderAgents();
  el("add").focus();
  el("notice").textContent = name + " joined the demo.";
};
el("transfer").onsubmit = event => {
  event.preventDefault();
  const to = el("recipient").value;
  if (selected.pending || to === selected.owner || !agents.some(([name]) => name === to)) return;
  selected.pending = to;
  selected.subject = "Waiting for " + to;
  record(selected, selected.owner + " requested a handoff to " + to + ".");
  renderTasks();
  renderAgents();
  el("notice").textContent = selected.owner + " keeps ownership until " + to + " accepts.";
  el("accept").focus();
};
el("withdraw").onclick = () => {
  if (!selected.pending) return;
  record(selected, selected.owner + " cancelled the handoff to " + selected.pending + ".");
  selected.pending = null;
  selected.subject = selected.owner + " kept ownership";
  renderTasks();
  renderAgents();
  el("recipient").focus();
  el("notice").textContent = selected.subject + " of " + selected.id + ".";
};
el("accept").onclick = () => {
  if (!selected.pending) return;
  const from = selected.owner;
  selected.owner = selected.pending;
  selected.pending = null;
  selected.subject = "Handoff accepted by " + selected.owner;
  record(selected, selected.owner + " accepted ownership from " + from + ".");
  renderTasks();
  renderAgents();
  el("recipient").focus();
  el("notice").textContent = selected.owner + " now owns " + selected.id + ".";
};

reset();
[
  ["Terrain previews", "Astra", "AT-21", "Running"],
  ["Label snapshots", "Fable", "AT-24", "Queued"],
  ["Control snapshots", "Opus", "AT-22", "Queued"]
].forEach(([job, agent, id, state], index) => {
  const item = node("li", "");
  const button = node("button", "", "line");
  const label = node("span", "");
  label.append(node("strong", job), node("span", agent + " · " + id));
  button.append(node("code", "0" + (index + 1)), label, node("span", state, "badge " + state));
  button.onclick = () => select(tasks.find(task => task.id === id), true);
  item.append(button);
  el("queue").append(item);
});
