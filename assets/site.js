// Shared header, footer and helpers. Edit CONFIG to change project name/contact.
const CONFIG = {
  name: "TNDSP",
  fullName: "Tamil Nadu Deficiency Statistics Project",
  tagline: "Understanding anaemia and hidden hunger in Tamil Nadu",
  contactEmail: "",          // e.g. "team@example.org" — used by the Join Us form
  linkedin: "",              // optional LinkedIn / Instagram URL
};

const DROP = '<svg viewBox="0 0 24 32" aria-hidden="true"><path d="M12 1C12 1 2 13.5 2 20a10 10 0 0 0 20 0C22 13.5 12 1 12 1Z"/></svg>';
const LOGO = `<svg viewBox="0 0 32 32" aria-hidden="true"><path d="M16 2S5 15 5 22a11 11 0 0 0 22 0C27 15 16 2 16 2Z" fill="#A4161A"/><rect x="11" y="20" width="3" height="6" rx="1" fill="#fff"/><rect x="15.5" y="16" width="3" height="10" rx="1" fill="#fff"/><rect x="20" y="22" width="3" height="4" rx="1" fill="#fff" opacity=".8"/></svg>`;

const RESOURCES = [
  ["guide.html", "Deficiency Guide", "Anaemia, iron, B12 and folate in plain language"],
  ["care.html", "Care Finder", "Government hospitals for free testing"],
  ["atlas.html", "TN Data Atlas", "District estimates and case forecasts"],
  ["schemes.html", "Support Schemes", "Nutrition schemes you can use"],
];

function header() {
  const here = location.pathname.split("/").pop() || "index.html";
  const cur = (f) => (f === here ? ' aria-current="page"' : "");
  return `<a class="skip" href="#main">Skip to content</a>
  <header class="site-head"><div class="wrap">
    <a class="brand" href="index.html">${LOGO}<div>${CONFIG.name}<small>${CONFIG.fullName}</small></div></a>
    <button class="menu-btn chip" aria-expanded="false" aria-controls="nav" style="display:none">Menu</button>
    <nav class="nav" id="nav" aria-label="Main">
      <a href="index.html"${cur("index.html")}>Home</a>
      <div class="dd"><button aria-expanded="false">Resources ▾</button>
        <div class="dd-menu">${RESOURCES.map(([h, t, d]) => `<a href="${h}"${cur(h)}>${t}<span>${d}</span></a>`).join("")}</div></div>
      <a href="impact.html"${cur("impact.html")}>Impact</a>
      <a href="about.html"${cur("about.html")}>About</a>
      <a class="cta" href="join.html">Join us</a>
    </nav>
  </div></header>`;
}

function footer() {
  return `<footer class="site-foot"><div class="wrap">
    <div class="foot-grid">
      <div><a class="brand" href="index.html" style="color:#fff">${LOGO}<div>${CONFIG.name}<small style="color:#9AA4B1">${CONFIG.fullName}</small></div></a>
        <p class="small" style="margin-top:14px">A student-run public health project using open survey data to raise awareness of anaemia and micronutrient deficiencies across Tamil Nadu.</p></div>
      <div><h3>Navigate</h3><ul><li><a href="index.html">Home</a></li><li><a href="impact.html">Impact</a></li><li><a href="about.html">About us</a></li><li><a href="join.html">Join us</a></li></ul></div>
      <div><h3>Resources</h3><ul>${RESOURCES.map(([h, t]) => `<li><a href="${h}">${t}</a></li>`).join("")}<li><a href="methodology.html">Methodology</a></li></ul></div>
      <div><h3>Connect</h3><ul>${CONFIG.linkedin ? `<li><a href="${CONFIG.linkedin}">LinkedIn</a></li>` : ""}<li><a href="join.html">Volunteer with us</a></li><li><a href="data/district_estimates.csv">Download our data</a></li></ul></div>
    </div>
    <div class="legal">© ${new Date().getFullYear()} ${CONFIG.fullName}. Information here is for awareness, not medical advice. In an emergency call 108.</div>
  </div></footer>`;
}

document.addEventListener("DOMContentLoaded", () => {
  document.body.insertAdjacentHTML("afterbegin", header());
  document.body.insertAdjacentHTML("beforeend", footer());
  const dd = document.querySelector(".dd");
  const ddb = dd.querySelector("button");
  ddb.addEventListener("click", (e) => { e.stopPropagation(); const o = dd.classList.toggle("open"); ddb.setAttribute("aria-expanded", o); });
  document.addEventListener("click", () => { dd.classList.remove("open"); ddb.setAttribute("aria-expanded", false); });
  const mb = document.querySelector(".menu-btn"), nav = document.getElementById("nav");
  const mq = matchMedia("(max-width:860px)");
  const sync = () => (mb.style.display = mq.matches ? "block" : "none"); sync(); mq.addEventListener("change", sync);
  mb.addEventListener("click", () => { const o = nav.classList.toggle("open"); mb.setAttribute("aria-expanded", o); });
});

// helpers
const fmt = (n) => Math.round(n).toLocaleString("en-IN");
const pct = (v) => Number(v).toFixed(1) + "%";
const fmtM = (n) => (n / 1e6).toFixed(1) + " million";
const fmtL = (n) => n >= 1e7 ? (n / 1e7).toFixed(2) + " crore" : (n / 1e5).toFixed(1) + " lakh";
const loadJSON = (u) => fetch(u).then((r) => r.json());
const GROUP_LABEL = {
  child_12_59m: "Children 1–4 yrs", child_5_9: "Children 5–9 yrs", adol_girls: "Adolescent girls 10–19",
  adol_boys: "Adolescent boys 10–19", women_20_59: "Women 20–59", wra_15_49: "Women 15–49",
  men_20_59: "Men 20–59", women_60p: "Women 60+", men_60p: "Men 60+", pregnant: "Pregnant women", lactating: "Breastfeeding mothers",
};
