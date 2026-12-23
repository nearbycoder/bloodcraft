// Picks out the visitor's system in the list of downloads. The page says the same without it.
(() => {
  const ua = navigator.userAgent, plat = navigator.userAgentData?.platform || navigator.platform || "";
  const phone = /Android|iPhone|iPad|Mobile/.test(ua) || (/Mac/.test(plat) && navigator.maxTouchPoints > 1);
  const os = phone ? "phone" : /Win/.test(plat) ? "windows" : /Mac/.test(plat) ? "macos" : /Linux|X11|CrOS/.test(plat + ua) ? "linux" : "";
  const arm = /aarch64|arm64|armv8/i.test(plat + ua);
  const row = document.querySelector(`[data-os="${os}"][data-cpu="${os === "macos" || arm ? "arm64" : "x86_64"}"]`);
  if (row) row.classList.add("yours");
  const words = {
    windows: "You seem to be on Windows. There is no Windows version yet, because Blood, the language the game is written in, has none.",
    macos: "You seem to be on a Mac. There is no Mac version yet.",
    phone: "Bloodcraft runs on computers, not on phones and tablets.",
    arm: "You seem to be on an ARM computer. There is no version for it yet.",
  };
  const say = row?.querySelector("a") ? "" : words[os === "linux" ? "arm" : os];
  if (say) for (const p of document.querySelectorAll("[data-yours]")) p.textContent = say;
})();
