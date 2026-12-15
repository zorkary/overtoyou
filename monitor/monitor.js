"use strict";

const byId = id => document.getElementById(id);
function node(tag, text, className = "") {
  const el = document.createElement(tag);
  el.textContent = text;
  el.className = className;
  return el;
}

let board, exactAgent, lastRead, selected, lastBoard, watchdog, filter = "Open";
const taskNames = new Map();
const priority = ["Handoff", "Blocked", "Waiting", "Ready", "Active", "Done"];

function state(item) {
  if (item.pending) return "Handoff";
  if (item.state === "blocked") return "Blocked";
  if (item.after) return "Waiting";
  return {ready: "Ready", active: "Active", done: "Done"}[item.state] || "Unknown";
}

function timeLabel(date) {
  const d = new Date(date);
  return Number.isNaN(d.getTime()) ? "—" : d.toISOString().slice(11, 19);
}

function display(name) {
  if (!name) return name;
  return name[0].toUpperCase() + name.slice(1);
}

function readable(slug) {
  return display(slug.replace(/[-_]+/g, " ").trim());
}

function indexNames(tasks) {
  // Distinct IDs can collapse to the same title, e.g. map-key and map_key.
  taskNames.clear();
  const ids = new Map();
  for (const {task} of tasks) {
    const title = readable(task);
    if (ids.has(title)) {
      const first = ids.get(title);
      taskNames.set(first, first);
      taskNames.set(task, task);
    } else {
      ids.set(title, task);
      taskNames.set(task, title);
    }
  }
}

function taskName(id) {
  return taskNames.get(id) || id;
}

function activity(offer, event) {
  if (offer) {
    return display(offer.owner) + " owns “" + taskName(offer.task) + "” until " +
      display(offer.pending) + " accepts the handoff.";
  }
  if (!event) return board.tasks.length ? "No recent changes." : "No tasks yet.";
  return describe(event, "“" + taskName(event.task) + "”") + ".";
}

function age(stamp) {
  const minutes = Math.floor((lastRead - Date.parse(stamp)) / 60000);
  if (!Number.isFinite(minutes)) return "—";
  if (minutes < 1) return "Now";
  if (minutes < 60) return minutes + "m ago";
  if (minutes < 1440) return Math.floor(minutes / 60) + "h ago";
  return Math.floor(minutes / 1440) + "d ago";
}

function describe(event, name) {
  const task = name || "the task";
  const verbs = {
    handoff: "offered " + task + " to " + display(event.pending),
    accept: "accepted " + (name || "ownership"),
    claim: "claimed " + task,
    resume: "resumed work" + (name ? " on " + name : ""),
    ready: name ? "marked " + name + " ready" : "marked ready",
    done: "finished " + task,
    block: "reported a blocker" + (name ? " on " + name : ""),
    cancel: "cancelled the handoff" + (name ? " of " + name : "")
  };
  return display(event.actor) + " " + (verbs[event.action] || "updated " + task);
}

function inspect(item) {
  byId("inspector").hidden = !item;
  if (!item) return;
  byId("task").textContent = taskName(item.task);
  byId("task-id").textContent = item.task;
  const detail = byId("detail");
  detail.replaceChildren();
  if (item.pending) {
    const route = node("div", "", "route");
    route.append(node("b", display(item.owner)), node("span", "→"), node("b", display(item.pending)));
    detail.append(route, node("p", display(item.owner) + " owns this task until " + display(item.pending) + " accepts."));
  } else {
    detail.append(node("strong", display(item.owner) + " · " + state(item)));
  }
  if (item.after) detail.append(node("p", "Depends on " + taskName(item.after) + "."));
  if (item.state === "blocked") detail.append(node("p", "Work is blocked. The reason stays in the CLI."));
  const events = item.events.map(event => {
    const li = node("li", "");
    const stamp = node("time", timeLabel(event.created));
    stamp.title = event.created;
    li.append(stamp, node("span", describe(event)));
    return li;
  });
  if (!events.length) events.push(node("li", "No activity recorded."));
  byId("timeline").replaceChildren(...events);
}

function renderRows(changed) {
  if (!board) return;
  const query = byId("search").value.trim().toLowerCase();
  const items = board.tasks.filter(t => {
    const matches = exactAgent && query === exactAgent ?
      t.owner === exactAgent || t.pending === exactAgent :
      [t.task, taskName(t.task), t.owner, t.pending].some(v => v && v.toLowerCase().includes(query));
    return matches && (filter === "Open" ? t.state !== "done" : state(t) === filter);
  }).sort((a, b) => priority.indexOf(state(a)) - priority.indexOf(state(b)));
  const chosen = items.find(t => t.task === selected) || items[0];
  selected = chosen?.task;
  const focus = document.activeElement?.dataset.task;
  const buttons = items.map(t => {
    const button = node("button", "", "columns row");
    button.dataset.task = t.task;
    button.setAttribute("aria-pressed", String(selected === t.task));
    button.setAttribute("aria-controls", "inspector");
    const owner = node("span", display(t.owner), "owner");
    if (t.pending) owner.append(node("span", " → " + display(t.pending), "to"));
    if (changed?.has(t.task)) button.classList.add("changed");
    const title = node("strong", taskName(t.task));
    title.title = t.task;
    if (t.after) title.append(node("small", "After " + taskName(t.after)));
    const updated = node("time", age(t.updated));
    updated.dateTime = t.updated;
    updated.title = t.updated;
    button.append(title, owner, node("span", state(t), "state " + state(t)), updated);
    button.onclick = () => {
      selected = t.task;
      renderRows();
      if (matchMedia("(max-width: 780px)").matches) {
        byId("task").focus({preventScroll: true});
        byId("inspector").scrollIntoView({block: "start"});
      }
    };
    return button;
  });
  byId("rows").replaceChildren(...buttons);
  if (focus) {
    const next = buttons.find(b => b.dataset.task === focus) || buttons[0] || byId("search");
    next.focus({preventScroll: true});
  }
  byId("empty").hidden = items.length > 0;
  byId("empty").textContent = query ? "No matching tasks." :
    filter === "Handoff" ? "No pending handoffs." :
    filter === "Done" ? "No completed tasks yet." : "No open tasks. New claims will appear here.";
  inspect(chosen);
}

function render(previous) {
  indexNames(board.tasks);
  byId("project").textContent = board.title || readable(board.project);
  byId("project").title = board.project;
  byId("members").textContent = board.agents.length + " joined";
  const open = board.tasks.filter(t => t.state !== "done");
  const offers = open.filter(t => t.pending).length;
  const blocked = open.filter(t => t.state === "blocked").length;
  byId("summary").textContent = open.length + " open  ·  " + offers +
    (offers === 1 ? " pending handoff" : " pending handoffs") + "  ·  " + blocked + " blocked";
  const recent = board.tasks.flatMap(item => item.events.map(e => ({...e, task: item.task})))
    .sort((a, b) => (b.id - a.id) || b.created.localeCompare(a.created)).slice(0, 4);
  const line = activity(open.find(t => t.pending), recent[0]);
  if (byId("activity").textContent !== line) byId("activity").textContent = line;
  byId("recent").replaceChildren(...recent.map(event => {
    const li = node("li", "");
    const stamp = node("time", timeLabel(event.created));
    stamp.title = event.created;
    li.append(stamp, node("strong", taskName(event.task)), node("span", describe(event)));
    return li;
  }));
  if (!recent.length) byId("recent").append(node("li", "No changes yet."));
  byId("agents").replaceChildren(...board.agents.map(name => {
    const li = node("li", "");
    const button = node("button", display(name));
    const count = open.filter(t => t.owner === name).length;
    const incoming = open.filter(t => t.pending === name).length;
    button.append(node("span", count + " owned" + (incoming ? " · " + incoming + " incoming" : "")));
    button.title = "Find open work for " + display(name);
    button.onclick = () => {
      exactAgent = name;
      byId("search").value = name;
      byId("filters").firstElementChild.click();
      byId("search").focus();
      byId("search").select();
    };
    li.append(button);
    return li;
  }));
  if (!board.agents.length) byId("agents").append(node("li", "No agents listed."));
  byId("sample").hidden = !board.example;
  const changed = new Set();
  if (previous) {
    const prior = new Map(previous.tasks.map(t => [t.task, t.events[0]?.id]));
    for (const t of board.tasks) {
      if (!prior.has(t.task) || t.events[0]?.id !== prior.get(t.task)) changed.add(t.task);
    }
  }
  renderRows(changed);
}

function duration(seconds) {
  const hours = Math.floor(seconds / 3600);
  const minutes = Math.floor(seconds / 60) % 60;
  const pad = n => String(n).padStart(2, "0");
  return (hours ? hours + ":" : "") + pad(minutes) + ":" + pad(seconds % 60);
}

function renderQueue(queue) {
  byId("queue").hidden = queue === undefined;
  const list = byId("jobs");
  const jobs = queue?.jobs || [];
  byId("queue-summary").textContent = !queue ? "Queue unavailable" :
    !jobs.length ? "No jobs" : queue.running + " running · " + queue.waiting + " waiting";
  const released = byId("released");
  const notice = queue?.released ? "“" + queue.released + "” left the queue." : "";
  if (released.textContent !== notice) {
    released.hidden = !notice;
    released.textContent = notice;
  }
  // Update in place so a ticking clock never moves focus or resets scrolling.
  while (list.children.length > jobs.length) list.lastElementChild.remove();
  let position = 0;
  jobs.forEach((job, index) => {
    let item = list.children[index];
    if (!item) {
      item = node("li", "");
      item.append(node("span", ""), node("time", ""), node("strong", ""));
      item.onanimationend = () => item.classList.remove("changed");
      list.append(item);
    }
    const [state, clock, label] = item.children;
    const running = job.state === "running";
    if (label.textContent !== job.label || item.dataset.state !== job.state) {
      item.dataset.state = job.state;
      item.classList.toggle("changed", !!lastBoard);
    }
    state.className = running ? "state Ready" : "state Waiting";
    if (!running) position++;
    state.textContent = running ? "Running" : position === 1 ? "Next in line" : "Waiting " + position;
    clock.dateTime = "PT" + job.seconds + "S";
    clock.textContent = duration(job.seconds);
    clock.title = running ? "Time running" : "Time waiting";
    label.textContent = job.label;
  });
}

function health(label, stale = false) {
  if (byId("health").textContent !== label) byId("health").textContent = label;
  byId("health").classList.toggle("stale", stale);
  if (stale) {
    byId("released").hidden = true;
    byId("released").textContent = "";
  }
}

function receive(payload) {
  const {sampled, unavailable, queue, ...data} = JSON.parse(payload);
  if (unavailable || (!data.example && Math.abs(Date.now() - sampled) > 8000)) {
    health("Updates paused", true);
    return;
  }
  clearTimeout(watchdog);
  if (!data.example) watchdog = setTimeout(() => health("Updates paused", true), 8000);
  health(data.example ? "Offline example" : "Monitoring");
  byId("updated").textContent = data.example ? "Fictional project" : "Last read " + timeLabel(sampled) + " UTC";
  renderQueue(queue);
  const key = JSON.stringify(data);
  lastRead = sampled;
  if (key === lastBoard) {
    for (const stamp of document.querySelectorAll(".row time")) stamp.textContent = age(stamp.dateTime);
    return;
  }
  const previous = board;
  board = data;
  render(previous);
  lastBoard = key;
}

function refresh() {
  const script = document.createElement("script");
  script.src = "snapshot.js?t=" + Date.now();
  script.onerror = () => {
    script.remove();
    clearTimeout(watchdog);
    health("Monitor stopped", true);
  };
  script.onload = () => {
    script.remove();
    if (!board?.example) setTimeout(refresh, 2000);
  };
  document.head.append(script);
}

byId("search").oninput = () => {
  exactAgent = null;
  renderRows();
};
for (const button of byId("filters").children) {
  button.onclick = () => {
    filter = button.dataset.filter;
    for (const tab of byId("filters").children) tab.setAttribute("aria-pressed", String(tab === button));
    renderRows();
  };
}
refresh();
