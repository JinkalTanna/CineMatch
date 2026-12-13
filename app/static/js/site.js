"use strict";

const csrf = document.querySelector('meta[name="csrf-token"]')?.content;
const root = document.documentElement;
const toast = document.getElementById("toast");
let toastTimer;

function notify(message) {
  toast.textContent = message;
  toast.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { toast.hidden = true; }, 3500);
}

function setTheme(theme) {
  root.dataset.theme = theme;
  const secure = location.protocol === "https:" ? "; Secure" : "";
  document.cookie = `cm_theme=${theme}; Path=/; Max-Age=31536000; SameSite=Lax${secure}`;
}

document.getElementById("theme-toggle")?.addEventListener("click", () => {
  const light = root.dataset.theme === "light" ||
    (root.dataset.theme === "system" && matchMedia("(prefers-color-scheme: light)").matches);
  setTheme(light ? "dark" : "light");
});

document.querySelector(".nav-toggle")?.addEventListener("click", (event) => {
  const open = document.getElementById("site-nav").classList.toggle("open");
  event.currentTarget.setAttribute("aria-expanded", String(open));
});

if (matchMedia("(max-width: 690px)").matches) {
  document.querySelector(".side-wrap")?.removeAttribute("open");
}

document.querySelectorAll("[data-password]").forEach((button) => {
  button.addEventListener("click", () => {
    const input = document.getElementById(button.dataset.password);
    const show = input.type === "password";
    input.type = show ? "text" : "password";
    button.textContent = show ? "Hide" : "Show";
    button.setAttribute("aria-label", `${show ? "Hide" : "Show"} password`);
  });
});

document.querySelectorAll("form[data-confirm]").forEach((form) => {
  form.addEventListener("submit", (event) => {
    if (!window.confirm(form.dataset.confirm)) event.preventDefault();
  });
});

document.querySelector("[data-share]")?.addEventListener("click", async () => {
  try {
    if (!navigator.clipboard) throw new Error("Clipboard unavailable");
    await navigator.clipboard.writeText(location.href);
    notify("Link copied.");
  } catch {
    window.prompt("Copy this title link", location.href);
  }
});

const viewUrl = document.querySelector("[data-view-url]")?.dataset.viewUrl;
if (viewUrl) {
  fetch(viewUrl, {method: "POST", headers: {"X-CSRFToken": csrf}}).catch(() => {});
}

document.querySelectorAll("form[data-watchlist]").forEach((form) => {
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const button = form.querySelector("button");
    const [, kind, id] = new URL(form.action).pathname.match(/\/watchlist\/([^/]+)\/(\d+)$/);
    button.disabled = true;
    try {
      const response = await fetch("/api/watchlist", {
        method: "POST",
        headers: {"Content-Type": "application/json", "X-CSRFToken": csrf},
        body: JSON.stringify({content_type: kind, tmdb_id: Number(id)}),
      });
      const result = await response.json();
      notify(result.message || "Unable to save this title.");
      if (result.success) button.setAttribute("aria-pressed", "true");
    } catch {
      notify("Unable to save this title. Try again.");
    } finally {
      button.disabled = false;
    }
  });
});

function addFavourite(row, host) {
  const chosen = host.closest("fieldset").querySelector(".chosen-titles");
  const key = `${row.content_type}:${row.tmdb_id}`;
  const inputs = [...chosen.querySelectorAll("input")];
  const existing = inputs.find((input) => input.value === key);
  if (inputs.filter((input) => input.checked).length >= 12 && !existing?.checked) {
    notify("Choose up to 12 favourites.");
    return;
  }
  if (existing) {
    existing.checked = true;
    return;
  }
  const label = document.createElement("label");
  label.className = "choice";
  const check = document.createElement("input");
  check.type = "checkbox";
  check.name = "selected_favourites";
  check.value = key;
  check.checked = true;
  label.append(check, ` ${row.title}`);
  chosen.append(label);
}

document.querySelectorAll(".live-search").forEach((host) => {
  const input = host.querySelector("input[type=search]");
  const list = host.querySelector(".suggestions");
  const picker = host.hasAttribute("data-picker");
  let timer;
  let controller;

  const close = () => {
    clearTimeout(timer);
    controller?.abort();
    list.hidden = true;
    list.replaceChildren();
  };

  function showMessage(message) {
    const note = document.createElement("p");
    note.textContent = message;
    list.replaceChildren(note);
    list.hidden = false;
  }

  input.addEventListener("input", () => {
    close();
    const q = input.value.trim();
    if (q.length < 2) return;
    timer = setTimeout(async () => {
      controller = new AbortController();
      try {
        const url = new URL(host.dataset.search, location.origin);
        url.search = new URLSearchParams({q, suggest: "1"}).toString();
        const response = await fetch(url, {signal: controller.signal});
        if (!response.ok) throw new Error("Search unavailable");
        const data = (await response.json()).data.results;
        if (!data.length) {
          showMessage("No matching titles.");
          return;
        }
        for (const row of data) {
          const item = document.createElement(picker ? "button" : "a");
          const meta = document.createElement("small");
          meta.textContent = `${row.content_type === "movie" ? "Movie" : "TV show"} ${row.release_date?.slice(0, 4) || ""}`;
          item.append(row.title, meta);
          if (picker) {
            item.type = "button";
            item.addEventListener("click", () => {
              addFavourite(row, host);
              input.value = "";
              input.focus();
              close();
            });
          } else {
            item.href = row.url;
          }
          list.append(item);
        }
        list.hidden = false;
      } catch (error) {
        if (error.name !== "AbortError") showMessage("Suggestions are temporarily unavailable.");
      }
    }, 280);
  });

  host.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && !list.hidden) {
      close();
      input.focus();
    } else if (event.key === "ArrowDown" && !list.hidden) {
      event.preventDefault();
      const options = [...list.querySelectorAll("a,button")];
      const next = options.indexOf(document.activeElement) + 1;
      options[next % options.length]?.focus();
    } else if (picker && event.key === "Enter" && event.target === input) {
      event.preventDefault();
      list.querySelector("button")?.click();
    }
  });
  host.addEventListener("focusout", (event) => {
    if (!host.contains(event.relatedTarget)) close();
  });
});

const wizard = document.querySelector("[data-wizard]");
if (wizard) {
  const steps = [...wizard.querySelectorAll("[data-step]")];
  const progress = wizard.querySelector(".wizard-progress");
  const back = wizard.querySelector("[data-back]");
  const next = wizard.querySelector("[data-next]");
  const finish = wizard.querySelector("[data-finish]");
  let position = 0;

  function displayStep() {
    steps.forEach((step, index) => { step.hidden = index !== position; });
    progress.hidden = false;
    progress.querySelector("span").textContent = `Step ${position + 1} of ${steps.length}`;
    progress.querySelector("progress").value = position + 1;
    back.hidden = position === 0;
    next.hidden = position === steps.length - 1;
    finish.hidden = !next.hidden;
  }

  function changeStep(delta) {
    position += delta;
    displayStep();
    const legend = steps[position].querySelector("legend");
    legend.tabIndex = -1;
    legend.focus();
  }

  back.addEventListener("click", () => changeStep(-1));
  next.addEventListener("click", () => changeStep(1));
  displayStep();
}
