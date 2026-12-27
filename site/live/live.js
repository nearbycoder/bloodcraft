// Waits until a piece of a world is nearly in view, and only then fetches anything for it. See piece.js.
// Where the browser cannot show one, a picture takes its place.
const picture = box => {
  if (box.classList.contains("still")) return;
  const img = new Image(); img.alt = "A piece of the world named Red Hollow: red moss and trees on top, and the stone, ores and caves below them.";
  img.width = 1400; img.height = 1050; img.src = "/live/still.webp"; img.style.cssText = "display:block;width:100%;height:auto;max-height:88svh;object-fit:contain";
  box.className = "still"; box.replaceChildren(img);
};
for (const box of document.querySelectorAll("[data-world]")) {
  const start = () => import("/live/piece.js").then(m => m.open(box, why => { console.info(why); picture(box) })).catch(() => picture(box));
  if (!("IntersectionObserver" in window)) start();
  else new IntersectionObserver((seen, o) => { if (seen.some(s => s.isIntersecting)) { o.disconnect(); start() } }, { rootMargin: "300px" }).observe(box);
}
