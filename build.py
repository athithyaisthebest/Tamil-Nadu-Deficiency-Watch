"""Builds site/*.html from pages/*.html: shared <head>, header, footer, home data, minified CSS, cache-busted URLs."""
import glob, os, re, json, hashlib, datetime

SITE = "." if os.path.isdir("assets") else "site"
FONTS = ("https://fonts.googleapis.com/css2?family=Hanken+Grotesk:wght@400;500;600&family=JetBrains+Mono&"
         "family=Newsreader:ital,opsz,wght@0,6..72,400;1,6..72,400&family=Noto+Sans+Tamil:wght@400;600&"
         "family=Noto+Serif+Tamil&display=swap")

HEAD = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{title}</title>
<meta name="description" content="{desc}">
<meta name="theme-color" content="#F4F3EF">
<meta property="og:title" content="{title}"><meta property="og:description" content="{desc}"><meta property="og:type" content="website">
<link rel="icon" href="assets/favicon.svg">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="preload" as="style" href="{fonts}" onload="this.onload=null;this.rel='stylesheet'">
<noscript><link rel="stylesheet" href="{fonts}"></noscript>
<style>{css}</style>
{extra}<script type="speculationrules">{{"prefetch":[{{"where":{{"href_matches":"/*"}},"eagerness":"moderate"}}]}}</script>
</head>
<body>
"""

LOGO = ('<svg viewBox="0 0 32 32" aria-hidden="true"><path d="M16 2S5 15 5 22a11 11 0 0 0 22 0C27 15 16 2 16 2Z" fill="#A4161A"/>'
        '<rect x="11" y="20" width="3" height="6" rx="1" fill="#FCFBF8"/><rect x="15.5" y="16" width="3" height="10" rx="1" fill="#FCFBF8"/>'
        '<rect x="20" y="22" width="3" height="4" rx="1" fill="#FCFBF8"/></svg>')
RES = [("guide.html", "Deficiency guide", "What anaemia, iron, B12 and folate actually are"),
       ("care.html", "Care finder", "Where to get a free blood test"),
       ("atlas.html", "TN data atlas", "Every district, in numbers"),
       ("schemes.html", "Support schemes", "Free supplements, meals and maternity money")]

def header(here):
    cur = lambda f: ' aria-current="page"' if f == here else ""
    menu = "".join(f'<a href="{h}"{cur(h)}>{t}<span>{d}</span></a>' for h, t, d in RES)
    return f"""<a class="skip" href="#main">Skip to content</a>
<header class="site-head"><div class="wrap">
  <a class="brand" href="index.html">{LOGO}tndsp</a>
  <button class="menu-btn chip" aria-expanded="false" aria-controls="nav"><i aria-hidden="true"></i>Menu</button>
  <nav class="nav" id="nav" aria-label="Main">
    <div class="dd"><button aria-expanded="false">Resources</button><div class="dd-menu">{menu}</div></div>
    <a href="impact.html"{cur("impact.html")}>Impact</a>
    <a href="about.html"{cur("about.html")}>About</a>
    <a class="cta" href="join.html">Join us</a>
  </nav>
</div></header>
"""

def footer():
    res = "".join(f'<li><a href="{h}">{t}</a></li>' for h, t, _ in RES)
    return f"""<footer class="site-foot"><div class="wrap">
  <div class="foot-grid">
    <div><a class="brand" href="index.html">{LOGO}tndsp</a>
      <p class="small" style="margin-top:14px;max-width:34ch">Tamil Nadu Deficiency Statistics Project. Run by students, built on public government survey data.</p></div>
    <div><h3>Project</h3><ul><li><a href="index.html">Home</a></li><li><a href="impact.html">Impact</a></li><li><a href="about.html">About us</a></li><li><a href="join.html">Join us</a></li></ul></div>
    <div><h3>Resources</h3><ul>{res}<li><a href="methodology.html">How we estimate</a></li></ul></div>
    <div><h3>Data</h3><ul><li><a href="data/district_estimates.csv">Download CSV</a></li><li><a href="https://github.com/athithyaisthebest/Tamil-Nadu-Deficiency-Watch">Code on GitHub</a></li></ul></div>
  </div>
  <div class="legal">© {datetime.date.today().year} TNDSP. All figures on this site are averages from our statistical model, not direct counts. For awareness only, not medical advice. In an emergency call 108. Not affiliated with ICMR or the Government of Tamil Nadu.</div>
</div></footer>
"""

def minify_css(s):
    s = re.sub(r"/\*.*?\*/", "", s, flags=re.S)
    s = re.sub(r"\s+", " ", s)
    s = re.sub(r"\s*([{};:,>])\s*", r"\1", s)
    return s.replace(";}", "}").strip()

CSS = minify_css(open(f"{SITE}/assets/style.css").read())
open(f"{SITE}/assets/style.min.css", "w").write(CSS)

# small inline payload for the home page (no extra request)
A = json.load(open(f"{SITE}/data/atlas.json"))
S = A["summary"]
top = sorted(A["districts"], key=lambda d: -d["anaemia_rate"])
HOME = {"cases": S["anaemia_cases"], "ci": S["anaemia_cases_ci"], "covered": S["covered_population"],
        "iron": S["iron_cases"], "b12": S["b12_cases"],
        "top": [[d["district"], d["anaemia_rate"]] for d in top[:8]]}

for p in glob.glob("pages/*.html"):
    s = open(p).read()
    m = re.match(r"<!--(.*?)\|(.*?)\|(.*?)-->\n", s, re.S)
    title, desc, extra = m.groups()
    name = os.path.basename(p)
    body = s[m.end():].replace("/*HOME_DATA*/", json.dumps(HOME, separators=(",", ":")))
    body = body.replace("</main>", "</main>\n" + footer() + '<script src="assets/site.js"></script>', 1)
    full_title = title if name == "index.html" else f"{title} · TNDSP"
    html = HEAD.format(title=full_title, desc=desc, fonts=FONTS, css=CSS, extra=(extra.strip() + "\n") if extra.strip() else "") + header(name) + body + "\n</body>\n</html>\n"
    open(f"{SITE}/{name}", "w").write(html)

# cache-busting: append ?v=<content hash> to every local asset/data reference
def ver(path):
    return hashlib.md5(open(f"{SITE}/{path}", "rb").read()).hexdigest()[:8]
pat = re.compile(r"((?:assets|data)/[\w.-]+\.(?:json|geojson|js|css|svg)\b)(?:\?v=[0-9a-f]+)?")
for p in glob.glob(f"{SITE}/*.html"):
    s = open(p).read()
    s = pat.sub(lambda m: m.group(1) + "?v=" + ver(m.group(1)) if os.path.exists(f"{SITE}/{m.group(1)}") else m.group(0), s)
    open(p, "w").write(s)
print("built", len(glob.glob("pages/*.html")), "pages")
