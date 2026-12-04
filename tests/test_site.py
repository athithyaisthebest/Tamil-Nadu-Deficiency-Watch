import asyncio, re, json
from playwright.async_api import async_playwright
BASE = "http://localhost:8765/"
PAGES = ["index.html","guide.html","care.html","atlas.html","schemes.html","impact.html","about.html","join.html","methodology.html"]
fails, passes = [], []
def check(cond, msg):
    (passes if cond else fails).append(msg)

async def route(r):
    u = r.request.url
    if "leaflet.min.js" in u: await r.fulfill(path="/home/claude/node_modules/leaflet/dist/leaflet.js")
    elif "leaflet.min.css" in u: await r.fulfill(path="/home/claude/node_modules/leaflet/dist/leaflet.css")
    elif "localhost" in u: await r.continue_()
    else: await r.fulfill(status=200, body="")   # fonts/tiles offline in sandbox

async def page_with_errors(b, vp=(1360, 900)):
    pg = await b.new_page(viewport={"width": vp[0], "height": vp[1]})
    await pg.route("**/*", route)
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    pg.on("response", lambda r: errs.append(f"HTTP {r.status} {r.url}") if "localhost" in r.url and r.status >= 400 else None)
    return pg, errs

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        # 1. every page loads without JS errors; collect internal links
        links = set()
        for name in PAGES:
            pg, errs = await page_with_errors(b)
            await pg.goto(BASE + name, wait_until="networkidle"); await pg.wait_for_timeout(500)
            check(not errs, f"{name}: no console/JS/404 errors {errs[:3]}")
            check(await pg.locator("header.site-head").count() == 1 and await pg.locator("footer.site-foot").count() == 1, f"{name}: header+footer present")
            for h in await pg.eval_on_selector_all("a[href]", "els => els.map(e => e.getAttribute('href'))"):
                if not h.startswith(("http", "mailto", "#")): links.add(h.split("#")[0].split("?")[0])
            await pg.close()
        # 2. internal links resolve
        pg, errs = await page_with_errors(b)
        for l in sorted(links):
            r = await pg.request.get(BASE + l)
            check(r.status == 200, f"link {l} -> {r.status}")
        await pg.close()

        # 3. home: hero, tiles, stats reveal, steps
        pg, errs = await page_with_errors(b)
        await pg.goto(BASE + "index.html", wait_until="networkidle")
        check(await pg.locator("#tiles a").count() == 4, "home: 4 district tiles")
        check(await pg.locator("#topbars .bar-row").count() == 8, "home: 8 top districts in Track step")
        await pg.locator("#dropgrid").scroll_into_view_if_needed(); await pg.wait_for_timeout(1800)
        check(await pg.locator("#dropgrid .on").count() == 7, "home: 7 of 20 drops filled after scroll")
        check((await pg.inner_text("#bigN")).strip() == "27.1", f"home: count-up lands on 27.1 ({await pg.inner_text('#bigN')})")
        check(await pg.locator(".hero .hl.on").count() == 1, "home: hero highlighter drawn")
        await pg.locator("#stepPanels > div").nth(3).scroll_into_view_if_needed(); await pg.wait_for_timeout(900)
        check(await pg.locator("#stepList li.active").get_attribute("data-i") == "3", "home: scrolling activates step 4")
        w = await pg.eval_on_selector("#topbars .fill", "e => e.style.width")
        check(w.endswith("%") and w != "0", f"home: track bars grow ({w})")
        await pg.fill(".search input", "tenkasi"); await pg.press(".search input", "Enter"); await pg.wait_for_load_state("networkidle"); await pg.wait_for_timeout(300)
        check("atlas.html" in pg.url and (await pg.inner_text("#panel h2")) == "Tirunelveli", "home search -> atlas Tirunelveli for Tenkasi")
        await pg.goto(BASE + "index.html", wait_until="networkidle")
        # dropdown
        await pg.click(".dd > button"); check(await pg.locator(".dd-menu").is_visible(), "nav: resources dropdown opens")
        await pg.mouse.click(5, 300); await pg.wait_for_timeout(300); check(not await pg.locator(".dd-menu").is_visible(), "nav: dropdown closes on outside click")
        await pg.close()

        # 4. guide: tabs, deep links, language toggle, no mixed language
        pg, errs = await page_with_errors(b)
        await pg.goto(BASE + "guide.html?section=Detection", wait_until="networkidle")
        vis = await pg.eval_on_selector_all("#panels article", "a => a.filter(x => !x.hidden).map(x => x.dataset.section)")
        check(vis == ["Detection"], f"guide: ?section=Detection deep link {vis}")
        ta_re = re.compile("[஀-௿]")
        for s in ["Basics","Iron","B12","Folate","Detection","Myths"]:
            await pg.click(f'#tabs button[data-s="{s}"]')
            txt = await pg.inner_text("#panels")
            check(not ta_re.search(txt), f"guide EN {s}: no Tamil characters")
            check(len(txt) > 300, f"guide EN {s}: has content")
        await pg.click("#langBtn")
        check(await pg.evaluate("document.documentElement.lang") == "ta", "guide: toggle sets lang=ta")
        for s in ["Basics","Iron","B12","Folate","Detection","Myths"]:
            await pg.click(f'#tabs button[data-s="{s}"]')
            txt = await pg.inner_text("#panels")
            latin_words = [w for w in re.findall(r"[A-Za-z]{4,}", txt) if w not in ("SAMPADA","IFA","CBC")]
            check(ta_re.search(txt) and len(latin_words) == 0, f"guide TA {s}: Tamil only (latin words: {latin_words[:6]})")
        check(ta_re.search(await pg.inner_text("h1")) is not None, "guide TA: heading translated")
        check(ta_re.search(await pg.inner_text("#tabs")) is not None, "guide TA: tab labels translated")
        await pg.reload(wait_until="networkidle")
        check(await pg.evaluate("document.documentElement.lang") == "ta", "guide: language persists on reload")
        await pg.click("#langBtn"); check(await pg.evaluate("document.documentElement.lang") == "en", "guide: toggle back to English")
        await pg.goto(BASE + "guide.html?section=Nonsense", wait_until="networkidle")
        vis = await pg.eval_on_selector_all("#panels article", "a => a.filter(x => !x.hidden).map(x => x.dataset.section)")
        check(vis == ["Basics"], "guide: bad section falls back to Basics")
        await pg.close()

        # 5. atlas
        pg, errs = await page_with_errors(b)
        await pg.goto(BASE + "atlas.html#Karur", wait_until="networkidle"); await pg.wait_for_timeout(500)
        check((await pg.inner_text("#panel h2")) == "Karur", "atlas: hash selects district")
        check(await pg.locator("#map path.leaflet-interactive").count() == 32, "atlas: 32 district polygons")
        check(await pg.locator("#ranking .bar-row").count() == 32, "atlas: 32 ranking rows")
        all_kpi = await pg.inner_text(".kpis")
        groups = await pg.eval_on_selector_all("#group option", "o => o.map(x => x.value)")
        metrics = await pg.eval_on_selector_all("#metric option", "o => o.map(x => x.value)")
        d = json.loads(await (await pg.request.get(BASE + "data/estimates.json")).text())
        karur = next(x for x in d["districts"] if x["district"] == "Karur")
        for g in groups[1:]:
            await pg.select_option("#group", g)
            k = await pg.inner_text(".kpis"); show = await pg.inner_text("#showing")
            exp = f"{karur['groups'][g]['prevalence']:.1f}%"
            check(exp in k and k != all_kpi, f"atlas panel follows group {g} (expects {exp})")
            check(await pg.locator("tr.hl").count() == 1, f"atlas: row highlighted for {g}")
            for m in metrics:
                await pg.select_option("#metric", m)
                v = await pg.eval_on_selector_all("#ranking .v", "e => e.map(x => x.textContent)")
                check(all(x and "NaN" not in x and "undefined" not in x for x in v), f"atlas ranking valid {g}/{m}")
                fills = await pg.eval_on_selector_all("#map path.leaflet-interactive", "e => new Set(e.map(x => x.getAttribute('fill'))).size")
                check(fills >= 2, f"atlas map coloured {g}/{m} ({fills} colours)")
        await pg.select_option("#group", "all"); await pg.select_option("#metric", "rate")
        check(await pg.inner_text(".kpis") == all_kpi, "atlas: back to all ages restores KPIs")
        check(await pg.locator("tr.hl").count() == 0, "atlas: no highlight for all ages")
        # ranking click
        await pg.click('#ranking .bar-row[data-d="Chennai"]')
        check((await pg.inner_text("#panel h2")) == "Chennai", "atlas: ranking click selects")
        # map click
        await pg.locator("#map path.leaflet-interactive").nth(5).click(force=True)
        check((await pg.inner_text("#panel h2")) != "Chennai", "atlas: map click selects")
        # search new district
        await pg.fill("#find", "Tenkasi"); await pg.press("#find", "Enter")
        check((await pg.inner_text("#panel h2")) == "Tirunelveli" and "Tenkasi" in await pg.inner_text("#panel"), "atlas: search new district Tenkasi -> Tirunelveli")
        await pg.fill("#find", "coimbatore"); await pg.press("#find", "Enter")
        check((await pg.inner_text("#panel h2")) == "Coimbatore", "atlas: case-insensitive search")
        await pg.fill("#find", "Narnia"); await pg.press("#find", "Enter")
        check((await pg.inner_text("#panel h2")) == "Coimbatore", "atlas: unknown search leaves selection")
        check(await pg.locator("#cmp .dot.tn").count() == 8, "atlas: state comparison drawn")
        await pg.goto(BASE + "atlas.html#Nowhere", wait_until="networkidle")
        check((await pg.inner_text("#panel h2")) == "Coimbatore", "atlas: bad hash falls back")
        check(not errs, f"atlas: no errors during interaction {errs[:3]}")
        await pg.close()

        # 6. care
        pg, errs = await page_with_errors(b)
        await pg.goto(BASE + "care.html", wait_until="networkidle")
        n = await pg.locator("#list .item").count(); check(n == 39, f"care: 39 hospitals listed ({n})")
        check(await pg.locator(".leaflet-marker-icon").count() == 39, "care: 39 markers")
        check("CARTO" not in await pg.content(), "care: no CARTO (needs key) tiles")
        await pg.select_option("#dist", "Chennai"); check(await pg.locator("#list .item").count() == 5, "care: district filter")
        await pg.fill("#q", "stanley"); check(await pg.locator("#list .item").count() == 1, "care: search + filter combine")
        await pg.fill("#q", "zzz"); check(await pg.locator("#list .empty").count() == 1, "care: empty state")
        await pg.select_option("#dist", ""); await pg.fill("#q", "")
        await pg.locator("#list .item").first.click(); check(await pg.locator(".leaflet-popup").count() == 1, "care: item click opens popup")
        check(not errs, f"care: no errors {errs[:3]}")
        await pg.close()

        # 7. schemes chips
        pg, errs = await page_with_errors(b)
        await pg.goto(BASE + "schemes.html", wait_until="networkidle")
        total = await pg.locator("article.scheme").count(); check(total == 8, f"schemes: 8 cards ({total})")
        for chip in ["TN Govt","Central Govt","Children","Adolescents","Women & mothers","Free meals","Cash support","Food"]:
            await pg.click(f'.chip:text-is("{chip}")')
            c = await pg.locator("article.scheme").count()
            pressed = await pg.locator('.chip[aria-pressed="true"]').inner_text()
            check(0 < c < total and pressed == chip, f"schemes chip {chip}: {c} cards")
        await pg.click('.chip:text-is("All")'); check(await pg.locator("article.scheme").count() == total, "schemes: All resets")
        await pg.close()

        # 8. impact + join + methodology
        pg, errs = await page_with_errors(b)
        await pg.goto(BASE + "impact.html", wait_until="networkidle")
        check(await pg.locator(".counters div").count() == 4 and await pg.locator(".empty").count() == 1, "impact: counters + empty state")
        await pg.goto(BASE + "join.html", wait_until="networkidle")
        await pg.click("button[type=submit]")
        check(await pg.evaluate("document.querySelector('#joinForm').checkValidity()") is False, "join: required fields enforced")
        await pg.fill("input[name=name]", "Test"); await pg.fill("input[name=email]", "a@b.co"); await pg.click("button[type=submit]")
        check("soon" in await pg.inner_text("#formNote"), "join: no email configured -> graceful message")
        await pg.goto(BASE + "methodology.html", wait_until="networkidle")
        check(await pg.locator("#bridgeTable tr").count() == 10 and await pg.locator("#fhTable tr").count() == 4, "methodology: tables generated")
        check("–" in await pg.inner_text("#r2range"), "methodology: R² range filled")
        await pg.close()

        # 9. mobile layout on every page
        for name in PAGES:
            pg, errs = await page_with_errors(b, (390, 844))
            await pg.goto(BASE + name, wait_until="networkidle"); await pg.wait_for_timeout(300)
            ow = await pg.evaluate("document.documentElement.scrollWidth - window.innerWidth")
            check(ow <= 1, f"mobile {name}: no horizontal overflow ({ow}px)")
            await pg.click(".menu-btn"); check(await pg.locator("#nav").is_visible(), f"mobile {name}: menu opens")
            if name in ("guide.html", "atlas.html", "index.html"):
                await pg.screenshot(path=f"/home/claude/shots/m_{name}.png", full_page=False)
            await pg.close()

        # 10. phone-specific behaviour
        ctx = await b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
        pg = await ctx.new_page(); await pg.route("**/*", route)
        errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.goto(BASE + "index.html", wait_until="networkidle")
        await pg.tap(".menu-btn"); await pg.wait_for_timeout(350)
        check(await pg.locator("#nav").is_visible() and await pg.get_attribute(".menu-btn", "aria-expanded") == "true", "phone: menu opens")
        check(await pg.locator('#nav a[href="atlas.html"]').is_visible(), "phone: resource links visible in menu")
        await pg.touchscreen.tap(195, 830); await pg.wait_for_timeout(200)
        check(not await pg.locator("#nav").is_visible(), "phone: tapping outside closes menu")
        # reveal animations exist and complete when scrolled
        n_rev = await pg.locator(".reveal").count()
        check(n_rev >= 3, f"phone: {n_rev} elements set to animate in")
        h = await pg.evaluate("document.body.scrollHeight")
        for y in range(0, h, 400): await pg.evaluate(f"window.scrollTo(0,{y})"); await pg.wait_for_timeout(60)
        await pg.wait_for_timeout(900)
        stuck = await pg.evaluate("[...document.querySelectorAll('.reveal:not(.in)')].length")
        check(stuck == 0, f"phone: all reveals finished after scrolling ({stuck} stuck)")
        # guide: content inside screen margins, tabs swipeable
        await pg.goto(BASE + "guide.html", wait_until="networkidle")
        box = await pg.locator("#panels article:not([hidden])").bounding_box()
        check(box["x"] >= 12 and box["x"] + box["width"] <= 378, f"phone guide: card inside margins ({box['x']:.0f}..{box['x']+box['width']:.0f})")
        await pg.tap('#tabs button[data-s="Myths"]'); await pg.wait_for_timeout(200)
        check(await pg.locator('article[data-section="Myths"]').is_visible(), "phone guide: tab tap switches section")
        # guide tab tap after scrolling down keeps you at the section start, not the page top
        await pg.goto(BASE + "guide.html", wait_until="networkidle")
        await pg.evaluate("window.scrollTo(0, 1400)"); await pg.wait_for_timeout(200)
        await pg.tap('#tabs button[data-s="Iron"]'); await pg.wait_for_timeout(400)
        y = await pg.evaluate("scrollY"); at = await pg.evaluate("document.querySelector('article[data-section=Iron]').getBoundingClientRect().top")
        tb = await pg.evaluate("document.getElementById('tabs').getBoundingClientRect().bottom")
        check(y > 200 and at >= tb - 2 and at < tb + 40, f"phone guide: tab tap lands at section start (scrollY {y:.0f}, article top {at:.0f}, tabs bottom {tb:.0f})")
        await pg.evaluate("window.scrollTo(0, 0)"); await pg.wait_for_timeout(100)
        await pg.tap('#tabs button[data-s="B12"]'); await pg.wait_for_timeout(300)
        check(await pg.evaluate("scrollY") < 5, "phone guide: tab tap at top of page doesn't jump")
        # atlas: table fits, map tap/rank tap brings panel into view
        await pg.goto(BASE + "atlas.html", wait_until="networkidle"); await pg.wait_for_timeout(400)
        ow = await pg.evaluate("(()=>{const t=document.querySelector('#panel table');const p=document.querySelector('#panel');return t.getBoundingClientRect().right-p.getBoundingClientRect().right})()")
        check(ow <= 1, f"phone atlas: table fits panel ({ow:.0f}px over)")
        await pg.locator('#ranking .bar-row[data-d="Madurai"]').scroll_into_view_if_needed()
        await pg.tap('#ranking .bar-row[data-d="Madurai"]'); await pg.wait_for_timeout(1200)
        top = await pg.evaluate("document.getElementById('panel').getBoundingClientRect().top")
        check((await pg.inner_text("#panel h2")) == "Madurai" and -5 < top < 300, f"phone atlas: tapping ranking scrolls to Madurai panel (top {top:.0f})")
        await pg.select_option("#group", "adol_girls"); await pg.wait_for_timeout(300)
        check("Adolescent girls" in await pg.inner_text("#showing"), "phone atlas: group change updates panel")
        # care: map above list
        await pg.goto(BASE + "care.html", wait_until="networkidle")
        mt = (await pg.locator("#map").bounding_box())["y"]; lt = (await pg.locator("#list").bounding_box())["y"]
        check(mt < lt, "phone care: map shown before list")
        check(not errs, f"phone: no JS errors {errs[:2]}")
        await ctx.close()
        await b.close()
    print(f"PASS {len(passes)}  FAIL {len(fails)}")
    for f in fails: print("FAIL:", f)
if __name__ == "__main__": asyncio.run(main())
