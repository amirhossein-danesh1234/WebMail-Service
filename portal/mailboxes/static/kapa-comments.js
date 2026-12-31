// Compile with Node 24 stripTypeScriptTypes for the HTML and Django shells.

function floatingPanel(panel) {
  let gesture;
  function move(left, top) {
    const rect = panel.getBoundingClientRect();
    panel.style.left =
      Math.max(8, Math.min(left, innerWidth - rect.width - 8)) + "px";
    panel.style.top =
      Math.max(8, Math.min(top, innerHeight - rect.height - 8)) + "px";
    panel.style.bottom = "auto";
  }
  let moved = false;
  const down = (e) => {
    if (
      e.button !== 0 ||
      !e.isPrimary ||
      (e.target instanceof Element &&
        e.target.closest(
          "button,textarea,input,label,a,select,[contenteditable]",
        ) &&
        !e.target.matches("label"))
    )
      return;
    moved = false;
    const { left, top } = panel.getBoundingClientRect();
    gesture = { id: e.pointerId, x: e.clientX, y: e.clientY, left, top };
  };
  const pointerMove = (e) => {
    if (!gesture || gesture.id !== e.pointerId) return;
    const dx = e.clientX - gesture.x,
      dy = e.clientY - gesture.y;
    if (!moved && Math.hypot(dx, dy) < 5) return;
    if (!moved) {
      moved = true;
      panel.setPointerCapture(e.pointerId);
    }
    e.preventDefault();
    move(gesture.left + dx, gesture.top + dy);
  };
  const release = () => {
    gesture = undefined;
  };
  const key = (e) => {
    if (e.target !== panel) return;
    const delta = {
      ArrowLeft: [-16, 0],
      ArrowRight: [16, 0],
      ArrowUp: [0, -16],
      ArrowDown: [0, 16],
    };
    if (!delta[e.key]) return;
    e.preventDefault();
    const [dx, dy] = delta[e.key],
      { left, top } = panel.getBoundingClientRect();
    move(left + dx, top + dy);
  };
  const clamp = () => {
    if (panel.style.top) {
      const { left, top } = panel.getBoundingClientRect();
      move(left, top);
    }
  };
  panel.addEventListener("pointerdown", down);
  panel.addEventListener("pointermove", pointerMove);
  window.addEventListener("pointerup", release);
  window.addEventListener("pointercancel", release);
  panel.addEventListener("keydown", key);
  window.addEventListener("resize", clamp);
  return () => {
    panel.removeEventListener("pointerdown", down);
    panel.removeEventListener("pointermove", pointerMove);
    window.removeEventListener("pointerup", release);
    window.removeEventListener("pointercancel", release);
    panel.removeEventListener("keydown", key);
    window.removeEventListener("resize", clamp);
    for (const key of ["left", "top", "bottom"])
      panel.style.removeProperty(key);
  };
}

(() => {
  function locate(el) {
    const unique = (s) =>
      document.querySelectorAll(s).length === 1 &&
      document.querySelector(s) === el;
    const safeId = (value) =>
      /^[a-zA-Z][a-zA-Z_-]{0,31}$/.test(value) &&
      !el.matches("input,select,textarea,[contenteditable]");
    const key = el.getAttribute("data-review-id");
    if (
      key &&
      safeId(key) &&
      /^[a-zA-Z][\w-]{0,55}$/.test(key) &&
      unique('[data-review-id="' + key + '"]')
    )
      return '[data-review-id="' + key + '"]';
    if (
      safeId(el.id) &&
      /^[a-zA-Z][\w-]{0,55}$/.test(el.id) &&
      unique("#" + el.id)
    )
      return "#" + el.id;
    const parts = [];
    let node = el;
    while (node && node !== document.body && parts.length < 14) {
      const tag = node.localName;
      if (!/^[a-z][a-z0-9-]{0,30}$/.test(tag)) return "unresolved";
      let index = 1;
      for (
        let prev = node.previousElementSibling;
        prev;
        prev = prev.previousElementSibling
      )
        if (prev.localName === tag) index++;
      parts.unshift(tag + ":nth-of-type(" + index + ")");
      node = node.parentElement;
    }
    const selector = "body > " + parts.join(" > ");
    return parts.length &&
      node === document.body &&
      selector.length <= 400 &&
      unique(selector)
      ? selector
      : "unresolved";
  }

  if (
    window !== window.top ||
    ![
      "admin.kappaut.ir",
      "kappaut.ir",
      "mail.kappaut.ir",
      "mail-admin.kappaut.ir",
    ].includes(location.host)
  )
    return;
  const path = location.pathname.startsWith("/invite/")
    ? "/login/"
    : location.pathname;
  const root = document.createElement("div");
  root.dir = "rtl";
  root.className = "kapa-comment";
  function control(text, run) {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = text;
    button.onclick = run;
    return button;
  }
  const start = control("✎", () => (active ? reset() : begin()));
  start.setAttribute("aria-label", "ثبت کامنت");
  let unbind;
  let toastTimer;
  const toast = document.createElement("div");
  toast.className = "kapa-toast";
  toast.setAttribute("role", "status");
  toast.textContent = "کامنت ثبت شد";
  const cancel = control("انصراف", reset);
  cancel.className = "kapa-cancel";
  const field = document.createElement("textarea");
  field.placeholder = "کامنت شما";
  field.setAttribute("aria-label", "کامنت شما");
  field.maxLength = 2000;
  const note = document.createElement("div");
  note.setAttribute("role", "status");
  const save = control("ثبت کامنت", submit);
  const actions = document.createElement("div");
  actions.className = "kapa-editor-actions";
  actions.append(save, cancel);
  let active = false,
    binding = "",
    nonce = "",
    targets = new Map(),
    marked = null;
  async function call(data) {
    const response = await fetch("https://team.kappaut.ir/api/comments", {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
    if (!response.ok) throw new Error(String(response.status));
    return response.json();
  }
  function clear() {
    if (marked && !targets.has(marked)) marked.classList.remove("kapa-mark");
    marked = null;
  }
  const events = [
    "pointerover",
    "pointerdown",
    "mousedown",
    "pointerup",
    "mouseup",
    "click",
    "auxclick",
    "submit",
  ];
  function escape(e) {
    if (e.key === "Escape") {
      e.stopImmediatePropagation();
      e.preventDefault();
      reset();
    }
  }
  function reset() {
    events.forEach((name) => window.removeEventListener(name, capture, true));
    window.removeEventListener("keydown", escape, true);
    active = false;
    unbind?.();
    unbind = undefined;
    for (const element of targets.keys()) element.classList.remove("kapa-mark");
    targets.clear();
    field.value = "";
    note.textContent = "";
    clear();
    root.removeAttribute("tabindex");
    root.classList.add("kapa-launch");
    root.replaceChildren(start, note);
  }
  function begin() {
    active = true;
    note.textContent = "";
    root.classList.remove("kapa-launch");
    nonce = crypto.randomUUID();
    note.textContent = "اهداف انتخاب‌شده (۰) · انتخاب هدف اختیاری است";
    root.tabIndex = 0;
    root.replaceChildren(field, note, actions);
    unbind = floatingPanel(root);
    events.forEach((name) => window.addEventListener(name, capture, true));
    window.addEventListener("keydown", escape, true);
  }
  function capture(e) {
    const el = e.target;
    if (!(el instanceof Element) || root.contains(el)) return;
    if (e.type !== "pointerover") {
      e.preventDefault();
      e.stopImmediatePropagation();
    }

    clear();
    if (
      el.closest("iframe,script,style,[hidden],[inert],[aria-hidden=true]") ||
      !el.getClientRects().length
    )
      return;
    marked = el;
    el.classList.add("kapa-mark");
    if (e.type === "click") {
      if (targets.has(el)) {
        targets.delete(el);
        el.classList.remove("kapa-mark");
      } else if (targets.size < 12) targets.set(el, locate(el));
      note.textContent = "اهداف انتخاب‌شده (" + targets.size + ")";
    }
  }
  async function submit() {
    if (!field.value.trim() || save.disabled) return;
    save.disabled = true;
    try {
      const selectors = [...targets].map(([el, selector]) =>
        el.isConnected && locate(el) === selector ? selector : "unresolved",
      );
      await call({
        action: "submit",
        path,
        targets: selectors,
        nonce,
        binding,
        body: field.value,
      });
      reset();
      document.body.append(toast);
      clearTimeout(toastTimer);
      toastTimer = setTimeout(() => toast.remove(), 3000);
    } catch (e) {
      if (["401", "403"].includes(e.message)) {
        reset();
        root.remove();
        binding = "";
      } else note.textContent = "ثبت نشد؛ دوباره تلاش کنید.";
    } finally {
      save.disabled = false;
    }
  }
  async function check() {
    const data = await call({ action: "access" }).catch((err) =>
      ["401", "403"].includes(err.message) ? null : undefined,
    );
    if (data === undefined) return;
    const next = data?.allowed ? data.binding : "";
    if (next !== binding) reset();
    binding = next;
    if (!binding) root.remove();
    else if (!root.isConnected) document.body.append(root);
  }
  check();
  window.addEventListener("focus", check);
  setInterval(check, 60000);
})();
