// Compile with Node 24 stripTypeScriptTypes for the HTML and Django shells.

(() => {
  function locate(el         ) {
    const unique = (s        ) =>
      document.querySelectorAll(s).length === 1 &&
      document.querySelector(s) === el;
    const safeId = (value        ) =>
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
    const parts           = [];
    let node                 = el;
    while (node && node !== document.body && parts.length < 14) {
      const tag         = node.localName;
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
  function control(text        , run            ) {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = text;
    button.onclick = run;
    return button;
  }
  const start = control("✎", () => (active ? reset() : begin()));
  start.setAttribute("aria-label","ثبت کامنت");
  const cancel = control("انصراف", reset);
  const field = document.createElement("textarea");
  field.placeholder = "کامنت شما";
  field.setAttribute("aria-label", "کامنت شما");
  field.maxLength = 2000;
  const note = document.createElement("div");
  note.setAttribute("role", "status");
  const save = control("ثبت", submit);
  let active = false,
    binding = "",
    nonce = "",
    targets = new Map                (),
    marked                 = null;
  async function call(data        ) {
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
    if(marked&&!targets.has(marked)) marked.classList.remove("kapa-mark");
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
  function escape(e               ) {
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
    for(const element of targets.keys())element.classList.remove("kapa-mark");
    targets.clear();
    field.value = "";
    note.textContent = "";
    clear();
    root.classList.add("kapa-launch");
    root.replaceChildren(start, note);
  }
  function begin() {
    active = true;
    note.textContent = "";
    root.classList.remove("kapa-launch");
    nonce=crypto.randomUUID();
    root.replaceChildren(field,save,cancel,note);
    events.forEach((name) => window.addEventListener(name, capture, true));
    window.addEventListener("keydown", escape, true);
  }
  function capture(e       ) {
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
      if(targets.has(el)){ targets.delete(el);el.classList.remove("kapa-mark"); }
      else if(targets.size<12)targets.set(el,locate(el));
      note.textContent="اهداف انتخاب‌شده ("+targets.size+")";
    }
  }
  async function submit() {
    if (!field.value.trim() || save.disabled) return;
    save.disabled = true;
    try {
      const selectors=[...targets].map(([el,selector])=>el.isConnected&&locate(el)===selector?selector:"unresolved");
      await call({
        action: "submit",
        path,
        targets: selectors,
        nonce,
        binding,
        body: field.value,
      });
      reset();
      note.textContent = "کامنت ثبت شد";
    } catch (e) {
      if (["401", "403"].includes((e         ).message)) {
        reset();
        root.remove();
        binding = "";
      } else note.textContent = "ثبت نشد؛ دوباره تلاش کنید.";
    } finally {
      save.disabled = false;
    }
  }
  async function check() {
    const data = await call({ action: "access" }).catch(() => null);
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
