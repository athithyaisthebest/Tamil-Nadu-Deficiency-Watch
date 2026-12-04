# TNDSP — Tamil Nadu Deficiency Statistics Project

A student-run awareness site on anaemia and micronutrient deficiency in Tamil Nadu, modelled on the structure of [tncsp.org](https://www.tncsp.org/): Home, Deficiency Guide, Care Finder, TN Data Atlas, Support Schemes, Impact, About and Join Us.

**Headline estimate:** about 27.1 million people aged 1+ in Tamil Nadu are anaemic in 2026 (95% range 25.3–29.2 million).

## Pages

| Page | What it does |
|---|---|
| `index.html` | Hero estimate, key survey findings, resource links, top districts |
| `guide.html` | Anaemia, iron, B12, folate, signs and testing, myths (`?section=Detection` etc.) |
| `care.html` | Map and filterable list of government medical college / HQ hospitals |
| `atlas.html` | District choropleth, group-wise cases with 95% ranges, rankings, state comparison |
| `schemes.html` | Filterable scheme cards: eligibility, benefits, documents, how to apply |
| `impact.html` | Campaign counters and cards, read from `data/impact.json` |
| `methodology.html` | Full model description, regression tables generated from the data |

## Updating content

- **Campaigns:** add entries to `data/impact.json` → `campaigns` (`title`, `place`, `date`, `reached`, `summary`, optional `photo` path) and update `counters`.
- **Contact email / LinkedIn:** set `CONFIG` at the top of `assets/site.js`. The Join form stays closed until `contactEmail` is set.
- **Hospitals:** edit `data/hospitals.json`.

## Re-running the model

`model/run_model.py` reads three public files (download into a `raw/` folder and edit the `RAW` path):

- `india.csv` — NFHS-5 district fact sheets: https://raw.githubusercontent.com/SaiSiddhardhaKalla/NFHS/main/India.csv
- `states.csv` — NFHS-5 state fact sheets: https://raw.githubusercontent.com/pratapvardhan/NFHS-5/master/NFHS-5-States.csv
- `census.csv` — Census 2011 districts: https://raw.githubusercontent.com/nishusharma1608/India-Census-2011-Analysis/master/india-districts-census-2011.csv

SAMPADA 2023–25 values (ICMR–NIN fact sheet, Nov 2026) are typed into `model/sampada_states.py`. Output: `data/estimates.json` and `data/district_estimates.csv`. Requires Python 3 and NumPy.

Method in brief: Fay–Herriot small-area regression on 653 NFHS-5 districts → cross-state logit regressions linking NFHS-5 to SAMPADA (35 states) → anchored to Tamil Nadu's SAMPADA values → multiplied by 2026 district populations → 4,000 Monte Carlo draws for uncertainty. See `methodology.html` for assumptions and limits.

## Hosting

Static site, no build step. On GitHub: Settings → Pages → Deploy from branch → `main` / root.

Data: ICMR–NIN SAMPADA; IIPS NFHS-5; Census of India. Map boundaries: HindustanTimesLabs/shapefiles (2011 districts). Not medical advice.

## Editing pages

Edit the files in `pages/`, then run `python3 build.py` from the folder *above* `site/` layout used here, or simply run it from the repo root after adjusting the `SITE` path (it is `site` by default; set it to `.` when running inside the repo). The build adds the shared header, footer, inlined CSS and cache-busting version numbers.
