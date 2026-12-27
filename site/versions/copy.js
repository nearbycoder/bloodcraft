// A button beside each sum that copies it, and an open fold for a link that leads into one. The page works without.
for (const code of document.querySelectorAll(".sums code")) {
  const b = document.createElement("button"); b.type = "button"; b.textContent = "Copy"; b.setAttribute("aria-label", `Copy the sum of ${code.previousElementSibling.textContent}`);
  b.onclick = async () => {
    try { await navigator.clipboard.writeText(code.textContent) } catch { getSelection().selectAllChildren(code); if (!document.execCommand("copy")) return }
    b.textContent = "Copied"; setTimeout(() => b.textContent = "Copy", 1800);
  };
  code.after(" ", b);
}
const open = () => { const at = document.getElementById(decodeURIComponent(location.hash.slice(1))), fold = at?.closest("details"); if (fold && !fold.open) { fold.open = true; at.scrollIntoView() } };
addEventListener("hashchange", open); open();
