// Films, the typed line, and the visitor's system in the list of downloads. The page says and shows the same without any of it.
(() => {
  const all = (q, el = document) => [...el.querySelectorAll(q)];
  const calm = matchMedia("(prefers-reduced-motion: reduce)"), upright = matchMedia("(max-aspect-ratio: 4/5)");
  const light = matchMedia("(prefers-color-scheme: light)"), root = document.documentElement;
  const thrifty = () => navigator.connection?.saveData === true;

  // A film lies over its own first picture. It is fetched when it is a screen away, runs while it is in view, and can be
  // stopped. data-film="/clip/open-{day,night}{,-tall}" is up to four films; each is there as .webm and .mp4.
  const kind = document.createElement("video").canPlayType('video/webm; codecs="av01.0.08M.08"') ? ".webm" : ".mp4";
  const address = box => box.dataset.film
    .replace("{day,night}", (root.dataset.theme || (light.matches ? "light" : "dark")) === "light" ? "day" : "night")
    .replace("{,-tall}", upright.matches ? "-tall" : "") + kind;
  const signs = { stop: "M8 5v14M16 5v14", go: "M8 5l11 7-11 7Z" };
  const boxes = all("[data-film]").map(box => {
    const v = document.createElement("video"), b = box.querySelector("[data-stop]"), label = b.getAttribute("aria-label");
    Object.assign(v, { muted: true, loop: true, playsInline: true, preload: "auto" });
    v.setAttribute("aria-hidden", "true"); v.tabIndex = -1;
    box.querySelector("picture").after(v);
    const it = { box, v, seen: false, stopped: calm.matches || thrifty() };
    it.sign = () => {
      b.setAttribute("aria-label", (it.stopped ? "Play " : "Stop ") + label);
      b.querySelector("path").setAttribute("d", it.stopped ? signs.go : signs.stop);
    };
    it.load = () => { const a = address(box); if (v.getAttribute("src") !== a) { box.classList.remove("on"); v.src = a } };
    it.run = () => {
      if (it.seen && !it.stopped) { it.load(); v.play().catch(() => {}) } else v.pause();
    };
    v.addEventListener("playing", () => box.classList.add("on"));
    b.hidden = false; b.addEventListener("click", () => { it.stopped = !it.stopped; it.sign(); it.run() });
    it.sign(); return it;
  });
  const of = el => boxes.find(i => i.box === el);
  const near = new IntersectionObserver(es => es.forEach(e => { const i = of(e.target); if (e.isIntersecting && !i.stopped) i.load() }), { rootMargin: "100% 0px" });
  const view = new IntersectionObserver(es => es.forEach(e => { const i = of(e.target); i.seen = e.isIntersecting; i.run() }), { threshold: .15 });
  // The first screen's picture comes before any film.
  const begin = () => boxes.forEach(i => { near.observe(i.box); view.observe(i.box) });
  document.readyState === "complete" ? begin() : addEventListener("load", begin);
  document.addEventListener("visibilitychange", () => boxes.forEach(i => document.hidden ? i.v.pause() : i.run()));
  const change = () => boxes.forEach(i => { if (i.v.src) { i.v.getAttribute("src") !== address(i.box) && i.run() } });
  upright.addEventListener("change", change); light.addEventListener("change", change);
  new MutationObserver(change).observe(root, { attributeFilter: ["data-theme"] });
  calm.addEventListener("change", () => boxes.forEach(i => { i.stopped = calm.matches; i.sign(); i.run() }));

  // What is said beside a film, in step with it, in seconds of the film: data-typed="from to" is typed out, letter by
  // letter, and the part it is in is "asking" until then; data-said="when" is the answer.
  for (const p of all("[data-typed]")) {
    const [from, to] = p.dataset.typed.split(" ").map(Number), span = p.querySelector("span"), words = span.textContent;
    const part = p.closest("section"), v = boxes.find(i => part.contains(i.box))?.v, answers = all("[data-said]", part);
    if (!v) continue;
    const shown = document.createElement("span"), rest = document.createElement("span"), read = document.createElement("span");
    read.className = "only-read"; read.textContent = words; rest.className = "untyped"; shown.className = "typed";
    for (const s of [shown, rest]) s.setAttribute("aria-hidden", "true");
    shown.textContent = words; span.replaceChildren(read, shown, rest);
    const step = () => {
      const t = v.currentTime, n = Math.max(0, Math.min(words.length, Math.round((t - from) / (to - from) * words.length)));
      if (shown.textContent.length !== n) { shown.textContent = words.slice(0, n); rest.textContent = words.slice(n) }
      part.classList.toggle("asking", t > .3 && t < to + .25);
      for (const a of answers) a.classList.toggle("unsaid", t > .3 && t < +a.dataset.said);
      if (!v.paused) requestAnimationFrame(step);
    };
    v.addEventListener("playing", step);
  }

  // Whoever climbs down through the cut stays in the middle of the screen (style.css). Here are the hands, and how deep it is.
  for (const m of all(".moth")) {
    const deep = m.querySelector("[data-deep]"), cut = m.closest(".cut"); let asked = false;
    const step = () => {
      asked = false;
      const block = cut.clientWidth / 24, n = Math.round((m.getBoundingClientRect().bottom - cut.getBoundingClientRect().top) / block - 10.4);
      deep.hidden = n < 1; deep.textContent = `${n} down`; if (!calm.matches) m.classList.toggle("other", n % 2 !== 0);
    };
    addEventListener("scroll", () => { if (!asked) { asked = true; requestAnimationFrame(step) } }, { passive: true }); step();
  }

  // The guide begins with a few rows, on a phone with a dozen; the button brings the others.
  for (const g of all(".guide")) {
    const more = document.createElement("button"), list = g.querySelector("ul"), n = list.children.length;
    more.type = "button"; more.className = "act more"; more.textContent = `See all ${n}`;
    more.addEventListener("click", () => { const next = [...list.children].find(e => !e.offsetParent) || list.lastElementChild; g.classList.remove("few"); next.tabIndex = -1; next.focus({ preventScroll: true }) });
    list.after(more); g.classList.add("few");
  }

  // A strip that a mouse can pull along. Touch, wheel and arrow keys do it by themselves.
  for (const el of all("[data-drag]")) {
    let from = null, speed = 0, last = 0;
    const slide = () => { if (from !== null || Math.abs(speed) < .4) return; el.scrollLeft -= speed; speed *= .95; requestAnimationFrame(slide) };
    el.addEventListener("pointerdown", e => { if (e.pointerType !== "mouse" || e.button) return; from = e.clientX + el.scrollLeft; last = e.clientX; speed = 0; el.setPointerCapture(e.pointerId); el.classList.add("held") });
    el.addEventListener("pointermove", e => { if (from === null) return; speed = e.clientX - last; last = e.clientX; el.scrollLeft = from - e.clientX });
    for (const k of ["pointerup", "pointercancel"]) el.addEventListener(k, () => { if (from === null) return; from = null; el.classList.remove("held"); calm.matches || slide() });
  }

  // The songs: one at a time, fetched when pressed. Without this script each has the browser's own controls.
  const songs = all("[data-song]").map(li => {
    const a = li.querySelector("audio"), wave = li.querySelector("svg"), name = li.querySelector("h3").textContent;
    const bars = document.createElement("div"), b = document.createElement("button"), box = document.createElement("div"), done = wave.cloneNode(true), at = document.createElement("input");
    a.controls = false; bars.className = "bars"; done.classList.add("done"); b.type = "button";
    Object.assign(at, { type: "range", min: 0, max: 100, step: 1, value: 0 }); at.setAttribute("aria-label", `Place in ${name}`);
    const [m, s] = li.querySelector("p").textContent.match(/(\d+):(\d+)/).slice(1).map(Number), long = m * 60 + s;
    const clock = t => `${Math.floor(t / 60)}:${String(Math.floor(t % 60)).padStart(2, "0")}`;
    const show = () => {
      const part = a.currentTime / (a.duration || long) * 100; at.value = part; li.style.setProperty("--at", part + "%");
      at.setAttribute("aria-valuetext", `${clock(a.currentTime)} of ${clock(a.duration || long)}`);
    };
    const sign = () => {
      b.setAttribute("aria-label", (a.paused ? "Play " : "Pause ") + name);
      b.innerHTML = `<svg viewBox="0 0 24 24" aria-hidden="true"><path ${a.paused ? 'd="M7 4l13 8-13 8Z"' : 'class="bar" d="M8 5v14M16 5v14"'}/></svg>`;
    };
    const tick = () => { show(); a.paused || requestAnimationFrame(tick) };
    b.addEventListener("click", () => { if (!a.paused) return a.pause(); for (const o of songs) o !== a && o.pause(); a.play().catch(() => {}) });
    at.addEventListener("input", () => { a.currentTime = at.value / 100 * (a.duration || long); show() });
    a.addEventListener("play", () => { sign(); tick() }); for (const k of ["pause", "ended"]) a.addEventListener(k, sign);
    wave.before(bars); box.append(wave, at, done); bars.append(b, box); sign(); show(); return a;
  });

  // Which computer is this?
  const ua = navigator.userAgent, plat = navigator.userAgentData?.platform || navigator.platform || "";
  const phone = /Android|iPhone|iPad|Mobile/.test(ua) || (/Mac/.test(plat) && navigator.maxTouchPoints > 1);
  const os = /Android/.test(ua) ? "android" : phone ? "phone" : /Win/.test(plat) ? "windows" : /Mac/.test(plat) ? "macos" : /Linux|X11|CrOS/.test(plat + ua) ? "linux" : "";
  const arm = /aarch64|arm64|armv8/i.test(plat + ua), row = document.querySelector(`[data-os="${os}"][data-cpu="${os === "macos" || os === "android" || arm ? "arm64" : "x86_64"}"]`);
  if (row) row.classList.add("yours");
  const ready = row?.querySelector("a.act"), top = document.querySelector(".open .act");
  if (ready && top) { top.href = ready.href; top.textContent = `Download for ${row.querySelector("h3").textContent}` }
  // Where there is nothing to download, the browser is the way in, once the game is there.
  const here = document.querySelector(".here:not([hidden])");
  if (!ready && here && top) { top.href = here.href; top.textContent = "Play in your browser"; here.hidden = true }
  const words = {
    windows: "The Windows version isn’t out yet. Linux is.", macos: "The Mac version isn’t out yet. Linux is.",
    phone: here ? "There is no app for iPhones yet. The browser version is early and has not been tried on one." : "It isn’t out for iPhones yet. Send yourself the link: bloodcraft.app", linux: "The version for your ARM computer isn’t out yet.", android: "The Android version isn’t out yet. Send yourself the link: bloodcraft.app",
  };
  if (!ready && words[os]) for (const p of all("[data-yours]")) p.textContent = words[os];
})();
