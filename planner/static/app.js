"use strict";

const $ = (id) => document.getElementById(id);
const state = {
  courses: [], courseId: null, archived: false, tasks: null, status: "all",
  coursesReady: false, loading: false, requestVersion: 0,
  creationRequest: null, task: null, detailVersion: 0, mode: "", busy: false, action: "", openerId: null,
};
const labels = {
  status: { pending: "В работе", completed: "Выполнена" },
  priority: { normal: "Обычный", high: "Высокий" },
};
const dateFormat = new Intl.DateTimeFormat("ru", { day: "numeric", month: "short", year: "numeric" });

function element(tag, className, value) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (value !== undefined) node.textContent = value;
  return node;
}

function icon(name, className = "ico") {
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("class", className);
  svg.setAttribute("aria-hidden", "true");
  const use = document.createElementNS(ns, "use");
  use.setAttribute("href", "#i-" + name);
  svg.append(use);
  return svg;
}

function readableDate(raw) {
  if (!raw) return "—";
  const value = /^\d{4}-\d{2}-\d{2}[ T]\d\d:\d\d:\d\d(?:\.\d+)?$/.test(raw)
    ? raw.replace(" ", "T") + "Z" : raw;
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "—" : dateFormat.format(date);
}

async function api(path, method = "GET", data) {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 20000);
  try {
    const options = { method, signal: controller.signal, cache: "no-store", headers: { Accept: "application/json" } };
    if (data !== undefined) {
      options.headers["Content-Type"] = "application/json";
      options.body = JSON.stringify(data);
    }
    const response = await fetch(path, options);
    const result = await response.json().catch(() => null);
    if (!response.ok || !result) {
      const error = new Error(result?.error || "Сервер не смог обработать запрос. Попробуйте ещё раз.");
      error.fields = result?.fields || {};
      error.status = response.status;
      throw error;
    }
    return result;
  } catch (error) {
    if (error.name === "TypeError" || error.name === "AbortError") {
      throw new Error("Нет ответа от сервера. Проверьте соединение и повторите попытку.");
    }
    throw error;
  } finally {
    clearTimeout(timeout);
  }
}

function announce(message) {
  $("toast").textContent = message;
  clearTimeout(announce.timer);
  announce.timer = setTimeout(() => { $("toast").textContent = ""; }, 4500);
}

function showListError(message = "") {
  $("list-error-text").textContent = message;
  $("list-error").hidden = !message;
}
function showDrawerError(message = "") {
  $("drawer-error").textContent = message;
  $("drawer-error").hidden = !message;
}
function showDrawerStatus(message = "") {
  $("drawer-status").textContent = message;
  $("drawer-status").hidden = !message;
}

function renderNavigation() {
  const course = state.courses.find((item) => item.id === state.courseId);
  $("current-course").textContent = course?.name || "Учебные курсы";
  $("course-list").replaceChildren(...state.courses.map((item) => {
    const button = element("button", "course-button", item.name);
    button.type = "button";
    const dot = element("span", "course-dot");
    button.prepend(dot);
    button.classList.toggle("selected", item.id === state.courseId);
    button.setAttribute("aria-pressed", String(item.id === state.courseId));
    button.onclick = () => selectView(item.id, state.archived);
    return button;
  }));
  for (const id of ["mobile-course", "task-course"]) {
    const select = $(id);
    select.replaceChildren(...state.courses.map((item) => new Option(item.name, String(item.id))));
    select.value = String(state.courseId);
  }
  $("mobile-course").disabled = !course;
  $("create").hidden = state.archived;
  $("create").disabled = !course;
  $("summary").hidden = state.archived;
  $("page-title").textContent = state.archived ? "Архив задач" : "Доска задач";
  $("tasks-title").textContent = state.archived ? "Задачи в архиве" : "Задачи курса";
  for (const [id, active] of [["board-nav", !state.archived], ["archive-nav", state.archived]]) {
    $(id).classList.toggle("active", active);
    if (active) $(id).setAttribute("aria-current", "page");
    else $(id).removeAttribute("aria-current");
  }
}

function selectView(courseId, archived) {
  if (courseId === state.courseId && archived === state.archived) return;
  state.courseId = courseId;
  state.archived = archived;
  renderNavigation();
  if (state.coursesReady && state.courseId !== null) loadTasks();
}

function taskTag(type, value) {
  const node = element("span", "tag " + type + " " + value, labels[type][value]);
  if (type === "priority") node.prepend(icon("flag"));
  return node;
}

function taskRow(task) {
  const row = element("tr");
  row.dataset.task = String(task.id);
  const titleCell = element("td");
  const button = element("button", "task-link");
  button.type = "button";
  button.dataset.open = String(task.id);
  const symbol = element("span", "task-symbol");
  symbol.append(icon(task.status === "completed" ? "done" : "file"));
  const text = element("span", "task-copy");
  text.append(element("span", "task-name", task.title), element("small", "task-date", "Создана " + readableDate(task.created_at)));
  button.append(symbol, text);
  titleCell.append(button);
  row.append(titleCell);
  for (const type of ["priority", "status"]) {
    const cell = element("td");
    cell.append(taskTag(type, task[type]));
    row.append(cell);
  }
  const last = element("td");
  last.append(icon("arrow", "ico row-arrow"));
  row.append(last);
  return row;
}

function renderList() {
  const tasks = state.tasks;
  const total = tasks?.length || 0;
  const complete = tasks?.filter((task) => task.status === "completed").length || 0;
  const percent = total ? Math.round(100 * complete / total) : 0;
  $("total-number").textContent = tasks ? total : "—";
  $("pending-number").textContent = tasks ? total - complete : "—";
  $("progress-number").textContent = tasks ? percent + "%" : "—";
  $("progress-caption").textContent = tasks ? complete + " из " + total : "";
  $("progress").value = percent;
  const visible = tasks?.filter((task) => state.status === "all" || task.status === state.status) || [];
  const focusedId = document.activeElement?.dataset.open;
  $("task-rows").replaceChildren(...visible.map(taskRow));
  if (focusedId) document.querySelector('[data-open="' + focusedId + '"]')?.focus({ preventScroll: true });
  $("table-wrap").hidden = !visible.length;
  const status = $("list-state");
  status.hidden = Boolean(visible.length);
  const isLoading = state.loading && tasks === null;
  let message = "";
  if (isLoading) message = "Загружаем доску…";
  else if (tasks === null) message = state.coursesReady && !state.courses.length ? "Пока нет доступных курсов." : "Список задач недоступен.";
  else if (tasks.length) message = "Задач с таким статусом пока нет.";
  else message = state.archived ? "В архиве этого курса пока нет задач." : "В этом курсе пока нет задач. Добавьте первую задачу.";
  if (!visible.length) {
    status.replaceChildren();
    if (isLoading) status.append(element("span", "spinner"));
    status.append(element("span", "", message));
  }
  $("list-panel").setAttribute("aria-busy", String(state.loading));
}

async function loadCourses() {
  const version = ++state.requestVersion;
  state.loading = true;
  showListError();
  renderList();
  try {
    const result = await api("/api/courses");
    if (version !== state.requestVersion) return;
    state.courses = result.courses;
    state.coursesReady = true;
    state.courseId = state.courses[0]?.id ?? null;
    renderNavigation();
    if (state.courseId !== null) return await loadTasks();
  } catch (error) {
    if (version === state.requestVersion) showListError(error.message);
  } finally {
    if (version === state.requestVersion) {
      state.loading = false;
      renderList();
    }
  }
}

async function loadTasks(background = false) {
  const version = ++state.requestVersion;
  if (!background) state.tasks = null;
  state.loading = true;
  if (!background) {
    showListError();
    renderList();
  }
  const query = new URLSearchParams({ course_id: state.courseId, archived: state.archived ? "1" : "0" });
  try {
    const result = await api("/api/tasks?" + query);
    if (version !== state.requestVersion) return;
    state.tasks = result.tasks;
    showListError();
    $("list-announcement").textContent = "Задач в списке: " + state.tasks.length + ".";
  } catch (error) {
    if (version === state.requestVersion) showListError(error.message);
  } finally {
    if (version === state.requestVersion) {
      state.loading = false;
      renderList();
    }
  }
}

function resetDrawer() {
  showDrawerError();
  showDrawerStatus();
  for (const id of ["details", "confirm-box", "task-form", "retry-detail"]) $(id).hidden = true;
  $("task-actions").hidden = false;
  $("title-error").hidden = true;
  $("task-title").removeAttribute("aria-invalid");
  state.action = "";
}

function openDrawer() {
  if (!$("drawer").open) $("drawer").showModal();
}
function closeDrawer() {
  if (!state.busy && $("drawer").open) $("drawer").close();
}

function showForm(task) {
  resetDrawer();
  state.mode = task ? "edit" : "create";
  state.task = task;
  if (!task) { state.openerId = null; state.creationRequest = null; }
  $("drawer-context").textContent = "Доска задач";
  $("drawer-title").textContent = task ? "Изменить задачу" : "Новая задача";
  $("task-title").value = task?.title || "";
  $("task-course").value = String(task ? task.course_id : state.courseId);
  $("task-course").disabled = Boolean(task);
  $("task-priority").value = task?.priority || "normal";
  $("save").textContent = task ? "Сохранить изменения" : "Создать задачу";
  updateCount();
  $("task-form").hidden = false;
  openDrawer();
  $("task-title").focus();
}

function setTaskDetails(task) {
  resetDrawer();
  state.task = task;
  state.mode = "details";
  $("drawer-context").textContent = task.archived ? "Архив · только просмотр" : "Карточка задачи";
  $("drawer-title").textContent = task.title;
  const fields = [
    ["Курс", task.course_name || state.courses.find((course) => course.id === task.course_id)?.name],
    ["Статус", taskTag("status", task.status)],
    ["Приоритет", taskTag("priority", task.priority)],
    ["Дата создания", readableDate(task.created_at)],
  ];
  if (task.completed_at) fields.push(["Дата завершения", readableDate(task.completed_at)]);
  $("detail-fields").replaceChildren(...fields.map(([name, value]) => {
    const group = element("div");
    const detail = element("dd");
    detail.append(value || "—");
    group.append(element("dt", "", name), detail);
    return group;
  }));
  $("task-actions").hidden = Boolean(task.archived);
  $("complete").hidden = task.status === "completed";
  $("details").hidden = false;
}

async function openTask(id) {
  resetDrawer();
  state.openerId = id;
  state.task = null;
  state.mode = "loading";
  const version = ++state.detailVersion;
  $("drawer-context").textContent = state.archived ? "Архив · только просмотр" : "Карточка задачи";
  $("drawer-title").textContent = "Карточка задачи";
  showDrawerStatus("Загружаем карточку…");
  openDrawer();
  $("drawer-title").focus();
  try {
    const result = await api("/api/tasks/" + id);
    if (version === state.detailVersion && $("drawer").open) setTaskDetails(result.task);
  } catch (error) {
    if (version !== state.detailVersion || !$("drawer").open) return;
    showDrawerStatus();
    showDrawerError(error.message);
    $("retry-detail").hidden = false;
  }
}

function updateCount() {
  $("title-count").textContent = Array.from($("task-title").value.trim()).length + " / 120";
}
function titleError(message) {
  $("title-error").textContent = message;
  $("title-error").hidden = !message;
  $("task-title").setAttribute("aria-invalid", String(Boolean(message)));
}

function askAction(action) {
  state.action = action;
  showDrawerError();
  $("task-actions").hidden = true;
  $("confirm-box").hidden = false;
  $("confirm-question").textContent = action === "complete"
    ? "Завершить задачу? Она останется выполненной."
    : "Архивировать задачу? В архиве она будет доступна только для просмотра.";
  $("confirm-action").textContent = action === "complete" ? "Завершить задачу" : "Архивировать";
  $("confirm-action").focus();
}

function setBusy(busy) {
  state.busy = busy;
  for (const id of ["save", "close-drawer", "cancel-form", "confirm-action", "cancel-action", "task-priority"]) $(id).disabled = busy;
  $("task-title").readOnly = busy;
  $("task-course").disabled = busy || state.mode === "edit";
  $("drawer").setAttribute("aria-busy", String(busy));
}

async function persist(path, method, data, message) {
  if (state.busy) return;
  setBusy(true);
  showDrawerError();
  showDrawerStatus("Сохраняем изменения…");
  try {
    const { task } = await api(path, method, data);
    if (task.course_id !== state.courseId) {
      state.courseId = task.course_id;
      state.tasks = null;
      renderNavigation();
    }
    if (state.tasks) {
      const tasks = state.tasks.filter((item) => item.id !== task.id);
      if (Boolean(task.archived) === state.archived) tasks.push(task);
      state.tasks = tasks.sort((a, b) => b.created_at.localeCompare(a.created_at) || b.id - a.id);
    }
    setBusy(false);
    closeDrawer();
    renderList();
    announce(message);
    await loadTasks(true);
  } catch (error) {
    if (state.mode === "create" && error.status >= 400 && error.status < 500) state.creationRequest = null;
    showDrawerError(error.message);
    if (error.fields?.title) titleError(String(error.fields.title));
    showDrawerStatus();
    setBusy(false);
  }
}

function saveTask(event) {
  event.preventDefault();
  if (state.busy) return;
  const title = $("task-title").value.trim();
  const size = Array.from(title).length;
  if (!size || size > 120) {
    titleError("Введите название длиной от 1 до 120 символов.");
    $("task-title").focus();
    return;
  }
  titleError("");
  const data = { title, priority: $("task-priority").value };
  if (state.mode === "edit") {
    data.version = state.task.version;
    persist("/api/tasks/" + state.task.id, "PATCH", data, "Изменения сохранены.");
  } else {
    data.course_id = Number($("task-course").value);
    const fingerprint = JSON.stringify(data);
    if (state.creationRequest && state.creationRequest.fingerprint !== fingerprint) {
      showDrawerError("Результат предыдущей отправки неизвестен. Верните прежние значения и повторите отправку либо проверьте список задач перед созданием новой.");
      return;
    }
    state.creationRequest ??= { fingerprint, id: crypto.randomUUID() };
    data.request_id = state.creationRequest.id;
    persist("/api/tasks", "POST", data, "Задача создана.");
  }
}

$("board-nav").onclick = () => selectView(state.courseId, false);
$("archive-nav").onclick = () => selectView(state.courseId, true);
$("mobile-course").onchange = (event) => selectView(Number(event.target.value), state.archived);
$("status-filter").onchange = (event) => { state.status = event.target.value; renderList(); };
$("retry").onclick = () => state.coursesReady ? loadTasks() : loadCourses();
$("task-rows").onclick = (event) => {
  const row = event.target.closest("tr[data-task]");
  if (row) openTask(Number(row.dataset.task));
};
$("create").onclick = () => showForm(null);
$("retry-detail").onclick = () => openTask(state.openerId);
$("close-drawer").onclick = closeDrawer;
$("drawer").addEventListener("cancel", (event) => { if (state.busy) event.preventDefault(); });
$("drawer").addEventListener("close", () => {
  ++state.detailVersion;
  const opener = state.openerId ? document.querySelector('[data-open="' + state.openerId + '"]') : $("create");
  (opener || $("status-filter")).focus({ preventScroll: true });
});
$("task-form").onsubmit = saveTask;
$("task-title").oninput = () => { titleError(""); updateCount(); };
$("edit").onclick = () => showForm(state.task);
$("cancel-form").onclick = () => {
  if (state.mode !== "edit") return closeDrawer();
  setTaskDetails(state.task);
  $("edit").focus();
};
$("complete").onclick = () => askAction("complete");
$("archive").onclick = () => askAction("archive");
$("cancel-action").onclick = () => {
  const previous = state.action;
  setTaskDetails(state.task);
  $(previous).focus();
};
$("confirm-action").onclick = () => {
  const message = state.action === "complete" ? "Задача завершена." : "Задача перемещена в архив.";
  persist("/api/tasks/" + state.task.id + "/" + state.action, "POST", {}, message);
};

function refreshIfIdle() {
  if (!document.hidden && state.coursesReady && state.courseId !== null && !state.loading && !$("drawer").open) loadTasks(true);
}
document.addEventListener("visibilitychange", refreshIfIdle);
setInterval(refreshIfIdle, 30000);
const today = new Date();
$("today").dateTime = [today.getFullYear(), String(today.getMonth() + 1).padStart(2, "0"), String(today.getDate()).padStart(2, "0")].join("-");
$("today").append(icon("calendar"), dateFormat.format(today));
loadCourses();
