// Day or night. Follows the computer until someone chooses; the choice stays on this computer and is forgotten again
// when it is what the computer says anyway. Runs in the head, so the first picture drawn is already the right one.
(() => {
  const root = document.documentElement, sys = matchMedia("(prefers-color-scheme: light)");
  let kept = null;
  try { kept = localStorage.getItem("theme") } catch {}
  const now = () => root.dataset.theme || (sys.matches ? "light" : "dark");
  // Pictures that differ by day and night: <source data-when="light"> and <source data-when="dark">.
  const dress = (from = document) => {
    for (const s of from.querySelectorAll("source[data-when]")) {
      const all = s.dataset.media ? s.dataset.media + " and " : "";
      s.media = root.dataset.theme ? (s.dataset.when === now() ? s.dataset.media || "all" : "not all") : `${all}(prefers-color-scheme: ${s.dataset.when})`;
    }
  };
  const tell = () => {
    for (const b of document.querySelectorAll("[data-turn]")) {
      const night = now() === "light";
      b.hidden = false;
      b.querySelector("span").textContent = night ? "Night" : "Day";
      b.setAttribute("aria-label", night ? "Turn to night, the dark theme" : "Turn to day, the light theme");
      b.querySelector("path").setAttribute("d", night ? "M20 14.5A8.5 8.5 0 0 1 9.5 4 8.5 8.5 0 1 0 20 14.5Z" : "M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8ZM12 2v2.5M12 19.5V22M2 12h2.5M19.500 12H22M5 5l1.700 1.700M17.300 17.300 19 19M19 5l-1.700 1.700M6.700 17.300 5 19");
    }
  };
  if (kept === "light" || kept === "dark") root.dataset.theme = kept;
  window.dress = dress;
  const wear = t => {
    if ((t === "light") === sys.matches) { delete root.dataset.theme } else root.dataset.theme = t;
    try { root.dataset.theme ? localStorage.setItem("theme", t) : localStorage.removeItem("theme") } catch {}
    dress(); tell();
  };
  addEventListener("DOMContentLoaded", () => {
    dress(); tell();
    sys.addEventListener("change", tell);
    document.addEventListener("click", e => {
      if (!e.target.closest("[data-turn]")) return;
      const t = now() === "light" ? "dark" : "light", big = document.querySelector("[data-scene] img");
      const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
      if (!document.startViewTransition || calm) return wear(t);
      document.startViewTransition(async () => { wear(t); if (big) await Promise.race([big.decode().catch(() => {}), new Promise(r => setTimeout(r, 1500))]) });
    });
  });
})();
