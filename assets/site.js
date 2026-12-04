// Behaviour + helpers. Header/footer HTML is written into each page at build time (see build.py).
const CONFIG = {
  contactEmail: "",          // e.g. "team@example.org" — used by the Join Us form
};
const DROP = '<svg viewBox="0 0 24 32" aria-hidden="true"><path d="M12 1C12 1 2 13.5 2 20a10 10 0 0 0 20 0C22 13.5 12 1 12 1Z"/></svg>';
const REDUCE = matchMedia("(prefers-reduced-motion: reduce)").matches;

// helpers
const fmt = (n) => Math.round(n).toLocaleString("en-IN");
const pct = (v) => Number(v).toFixed(1) + "%";
const fmtM = (n) => (n / 1e6).toFixed(1) + " million";
const fmtL = (n) => n >= 1e7 ? (n / 1e7).toFixed(2) + " crore" : (n / 1e5).toFixed(1) + " lakh";
const loadJSON = (u) => fetch(u).then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); });
const GROUP_LABEL = {
  child_12_59m: "Children 1–4 yrs", child_5_9: "Children 5–9 yrs", adol_girls: "Adolescent girls 10–19",
  adol_boys: "Adolescent boys 10–19", women_20_59: "Women 20–59", wra_15_49: "Women 15–49",
  men_20_59: "Men 20–59", women_60p: "Women 60+", men_60p: "Men 60+", pregnant: "Pregnant women", lactating: "Breastfeeding mothers",
};

// count a number up when it scrolls into view
function countUp(el, to, {dur = 1100, decimals = 0, suffix = ""} = {}) {
  const set = (v) => (el.textContent = v.toFixed(decimals) + suffix);
  if (REDUCE) return set(to);
  const t0 = performance.now();
  const step = (t) => { const k = Math.min(1, (t - t0) / dur); set(to * (1 - Math.pow(1 - k, 3))); if (k < 1) requestAnimationFrame(step); };
  requestAnimationFrame(step);
}

// highlighter marks sweep in when visible
const markIO = "IntersectionObserver" in window ? new IntersectionObserver((es) => es.forEach((e) => {
  if (e.isIntersecting) { e.target.classList.add("on"); markIO.unobserve(e.target); }
}), {rootMargin: "0px 0px -15% 0px"}) : null;
function watchMarks(root = document) { root.querySelectorAll(".hl:not(.on):not(.manual)").forEach((el) => markIO ? markIO.observe(el) : el.classList.add("on")); }



// gentle fade-up for cards and sections as they scroll into view (phones and desktop)
const REVEAL = ".sheet,.card,.tiles,.res,.facts,.roles,.counters,.story>div,.scheme,.empty,.guide nav,.prose>h2,.prose>ul,.cmp,.sources";
function reveal(root = document) {
  if (REDUCE || !("IntersectionObserver" in window)) return;
  const desktopSteps = matchMedia("(min-width: 861px)").matches;
  const io = reveal.io || (reveal.io = new IntersectionObserver((es) => es.forEach((e) => {
    if (e.isIntersecting) { e.target.classList.add("in"); reveal.io.unobserve(e.target); }
  }), {rootMargin: "0px 0px -8% 0px", threshold: 0.01}));
  root.querySelectorAll(REVEAL).forEach((el) => {
    if (el.classList.contains("reveal") || el.closest(".panel") && el !== el.closest(".panel") || (desktopSteps && el.closest("#stepPanels"))) return;
    if (el.closest("header,.guide article")) return;
    const r = el.getBoundingClientRect();
    if (r.top < innerHeight * 0.9 && r.bottom > 0) return;   // already on screen at load: leave it alone
    el.classList.add("reveal"); io.observe(el);
  });
}
// on phones, bring an element into view smoothly
const isPhone = () => matchMedia("(max-width: 980px)").matches;
function bringIntoView(el) { if (el) el.scrollIntoView({behavior: REDUCE ? "auto" : "smooth", block: "start"}); }

(function nav() {
  const dd = document.querySelector(".dd");
  if (dd) {
    const b = dd.querySelector("button");
    const set = (o) => { dd.classList.toggle("open", o); b.setAttribute("aria-expanded", o); };
    b.addEventListener("click", (e) => { e.stopPropagation(); set(!dd.classList.contains("open")); });
    document.addEventListener("click", () => set(false));
    document.addEventListener("keydown", (e) => e.key === "Escape" && set(false));
  }
  const mb = document.querySelector(".menu-btn"), nav = document.getElementById("nav");
  if (mb) {
    mb.addEventListener("click", (e) => { e.stopPropagation(); mb.setAttribute("aria-expanded", nav.classList.toggle("open")); });
    nav.addEventListener("click", (e) => { if (e.target.closest("a")) { nav.classList.remove("open"); mb.setAttribute("aria-expanded", false); } });
    document.addEventListener("click", (e) => { if (!nav.contains(e.target)) { nav.classList.remove("open"); mb.setAttribute("aria-expanded", false); } });
  }
  watchMarks();
  reveal();
})();
