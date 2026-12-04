"""
Tamil Nadu district anaemia & micronutrient deficiency estimates (2026).

Stage A  Fay-Herriot small-area regression on 700+ NFHS-5 districts (logit scale,
         state fixed effects + nutrition/social covariates) -> denoised district values.
Stage B  Cross-state "bridge" regressions: SAMPADA 2023-25 (venous blood) on NFHS-5
         (capillary blood), 35 states -> slope that converts a district's NFHS signal
         into the SAMPADA scale.  Anchored on Tamil Nadu's own SAMPADA value.
Stage C  2026 population by district x age/sex group -> case counts.
Stage D  Monte Carlo (4,000 draws) for 95% uncertainty intervals.
Stage E  Iron deficiency from SAMPADA Table 4 grade mixture; B12/folate from national
         rural/urban rates weighted by each district's urban share.
"""
import csv, json, math, sys
import numpy as np
sys.path.insert(0, "model")
from sampada_states import STATES, GROUPS, TN_CI, NAT, MILD, ID_BY_GRADE, MICRO

RAW = "raw"
OUT = "data"
rng = np.random.default_rng(2026)
logit = lambda p: np.log(p / (1 - p))
expit = lambda x: 1 / (1 + np.exp(-x))

def num(s):
    try:
        v = float(str(s).strip().strip("()*").replace(",", ""))
        return v if v > 0 else None
    except ValueError:
        return None

# ---------------------------------------------------------------- Stage A
rows = list(csv.DictReader(open(f"{RAW}/india.csv")))
STATE_FIX = {"Chhattisgarh ": "Chhattisgarh", "Dadra & Nagar Haveli": "DNHDD", "Daman & Diu": "DNHDD"}
IND = {
    "child": "Children age 6-59 months who are anaemic ",
    "women": "Nonpregnant women age 15-49 years who are anaemic ",
    "girls": "All women age 15-19 years who are anaemic (%)",
}
COV = {
    "stunt": "Children under 5 years who are stunted (height for age) (%)",
    "uwt": "Children under 5 years who are underweight (weight for age) (%)",
    "bmi": "Women whose Body Mass Index (BMI) is below normal (BMI <18)",
    "school": "Women with 10 or more years of schooling (%)",
    "ifa": "Mothers who consumed iron folic acid for 100 days or more when they were pregnant (%)",
    "sanit": "Population living in households that use an improved sanitation facility (%)",
    "fuel": "Households using clean fuel for cooking (%)",
}
dist = {}
for r in rows:
    st = STATE_FIX.get(r["State"], r["State"])
    key = (st, r["DISTRICT"])
    d = dist.setdefault(key, {"state": st, "name": r["District"].strip(), "code": r["DISTRICT"].rsplit("_", 1)[-1]})
    for k, lab in {**IND, **COV}.items():
        if r["Indicator"] == lab:
            d[k] = num(r["NFHS 5"])
    if r["Indicator"] == "Population below age 15 years (%)":
        d["u15"] = num(r["NFHS 5"])

# Assumed effective sample sizes per district (NFHS-5 district samples x design effect ~1.5)
NEFF = {"child": 150, "women": 500, "girls": 80}
cov_keys = list(COV)
fh = {}
for k in IND:
    D = [d for d in dist.values() if d.get(k) and all(d.get(c) for c in cov_keys)]
    states = sorted({d["state"] for d in D})
    y = np.array([logit(d[k] / 100) for d in D])
    p = np.array([d[k] / 100 for d in D])
    psi = 1 / (NEFF[k] * p * (1 - p))               # sampling variance on logit scale
    X = np.column_stack([logit(np.clip(np.array([d[c] for d in D]) / 100, .005, .995)) for c in cov_keys])
    X = (X - X.mean(0)) / X.std(0)
    S = np.array([[d["state"] == s for s in states] for d in D], float)
    Z = np.column_stack([S, X])
    sig2 = 0.05
    for _ in range(50):                               # iterate WLS / moment estimate of sigma_u^2
        w = 1 / (sig2 + psi)
        beta = np.linalg.solve(Z.T @ (Z * w[:, None]), Z.T @ (w * y))
        res = y - Z @ beta
        n, q = Z.shape
        sig2 = max(0.002, (res @ res) / (n - q) - psi.mean())
    gamma = sig2 / (sig2 + psi)
    eblup = gamma * y + (1 - gamma) * (Z @ beta)
    pvar = gamma * psi
    ss_tot = ((y - y.mean()) ** 2).sum()
    r2 = 1 - (res @ res) / ss_tot
    fh[k] = {"sigma_u2": round(float(sig2), 4), "r2": round(float(r2), 3), "n": len(D),
             "covariates": {c: round(float(b), 3) for c, b in zip(cov_keys, beta[len(states):])}}
    for d, e, v, g in zip(D, eblup, pvar, gamma):
        d[k + "_eb"], d[k + "_pv"], d[k + "_gamma"] = e, v, g
    print(f"FH {k}: n={len(D)} R2={r2:.3f} sigma_u2={sig2:.4f} mean shrink={1-gamma.mean():.2f}")

tn = sorted([d for d in dist.values() if d["state"] == "Tamil Nadu"], key=lambda d: d["name"])
print("TN districts:", len(tn), "missing EBLUP:", [d["name"] for d in tn if not all(d.get(k + "_eb") is not None for k in IND)])

# ---------------------------------------------------------------- Stage B
srows = list(csv.DictReader(open(f"{RAW}/states.csv")))
NFHS_STATE = {"child": "92.", "women": "93.", "girls": "96."}
nst = {}
for r in srows:
    nm = {"NCT Delhi": "Delhi"}.get(r["state"], r["state"])
    for k, pre in NFHS_STATE.items():
        if r["indicator"].startswith(pre):
            nst.setdefault(nm, {})[k] = num(r["nfhs5_total"])
SNAME = {"Dadra & Nagar Haveli and Daman & Diu": "Dadra & Nagar Haveli and Daman & Diu"}
bridge = {}
for gi, g in enumerate(GROUPS):
    best = None; cands = []
    for k in IND:
        xs, ys = [], []
        for s, v in STATES.items():
            if s == "India" or s not in nst or not nst[s].get(k):
                continue
            xs.append(logit(nst[s][k] / 100)); ys.append(logit(v[gi] / 100))
        xs, ys = np.array(xs), np.array(ys)
        A = np.column_stack([np.ones_like(xs), xs])
        coef, *_ = np.linalg.lstsq(A, ys, rcond=None)
        res = ys - A @ coef
        s2 = res @ res / (len(xs) - 2)
        se = math.sqrt(s2 / ((xs - xs.mean()) ** 2).sum())
        r2 = 1 - res @ res / ((ys - ys.mean()) ** 2).sum()
        cand = {"predictor": k, "slope": float(coef[1]), "intercept": float(coef[0]), "se": se,
                "r2": float(r2), "n": len(xs)}
        cands.append({"predictor": k, "slope": round(float(coef[1]), 3), "r2": round(float(r2), 3)})
        if best is None or r2 > best["r2"]:
            best = cand
    best["candidates"] = cands
    bridge[g] = best
    print(f"Bridge {g:14s} <- NFHS {best['predictor']:6s} slope={best['slope']:.2f}±{best['se']:.2f} R2={best['r2']:.2f} n={best['n']}")
# pregnant / lactating: no state SAMPADA -> borrow WRA bridge; TN anchor = national shifted by TN-vs-India WRA logit gap
gap = logit(STATES["Tamil Nadu"][5] / 100) - logit(STATES["India"][5] / 100)
anchor = {g: STATES["Tamil Nadu"][i] / 100 for i, g in enumerate(GROUPS)}
anchor_se = {g: (logit(TN_CI[g][1] / 100) - logit(TN_CI[g][0] / 100)) / 3.92 for g in GROUPS}
for g in ("pregnant", "lactating"):
    tot, mild, lo, hi = NAT[g]
    anchor[g] = float(expit(logit(tot / 100) + gap))
    anchor_se[g] = math.hypot((logit(hi / 100) - logit(lo / 100)) / 3.92, anchor_se["wra_15_49"])
    bridge[g] = dict(bridge["wra_15_49"])
ALLG = GROUPS + ["pregnant", "lactating"]
tn_state_nfhs = {k: logit(nst["Tamil Nadu"][k] / 100) for k in IND}

# ---------------------------------------------------------------- Stage C  population 2026
census = {r["District name"]: r for r in csv.DictReader(open(f"{RAW}/census.csv")) if r["State name"].upper() == "TAMIL NADU"}
NAMEFIX = {"Theni": "Theni", "Kancheepuram": "Kancheepuram"}
TN2026 = 77_582_000                    # Technical Group on Population Projections, 1 Jul 2026
tot2011 = sum(int(r["Population"]) for r in census.values())
SHARE = {"0_4": .058, "5_9": .063, "10_19": .136, "20_59": .585, "60p": .158}
MALE = {"0_4": .512, "5_9": .512, "10_19": .512, "20_59": .496, "60p": .47}
BIRTHS = 0.012 * TN2026                # crude birth rate ~12/1000
u15_tn = np.average([d["u15"] for d in tn], weights=[int(census[d["name"].strip()]["Population"]) for d in tn])

def pops(d):
    c = census[d["name"].strip()]
    P = TN2026 * int(c["Population"]) / tot2011
    f = d["u15"] / u15_tn                          # district child-share adjustment
    sh = {k: v * (f if k in ("0_4", "5_9", "10_19") else 1) for k, v in SHARE.items()}
    young = sh["0_4"] + sh["5_9"] + sh["10_19"]
    adult_scale = (1 - young) / (sh["20_59"] + sh["60p"])
    sh["20_59"] *= adult_scale; sh["60p"] *= adult_scale
    births = BIRTHS * (P * sh["20_59"]) / (TN2026 * SHARE["20_59"])
    preg, lact = births * 0.75, births * 1.0
    w2059 = P * sh["20_59"] * (1 - MALE["20_59"])
    return P, {
        "child_12_59m": P * sh["0_4"] * 0.8,
        "child_5_9": P * sh["5_9"],
        "adol_girls": P * sh["10_19"] * (1 - MALE["10_19"]),
        "adol_boys": P * sh["10_19"] * MALE["10_19"],
        "women_20_59": w2059 - preg - lact,
        "men_20_59": P * sh["20_59"] * MALE["20_59"],
        "women_60p": P * sh["60p"] * (1 - MALE["60p"]),
        "men_60p": P * sh["60p"] * MALE["60p"],
        "pregnant": preg, "lactating": lact,
    }, int(c["Urban_Households"]) / int(c["Households"])

POPG = [g for g in ALLG if g != "wra_15_49"]   # WRA overlaps other groups -> prevalence only

# ---------------------------------------------------------------- Stage D  point + Monte Carlo
N = 4000
dpop = {}
for d in tn:
    d["pop"], dpop[d["name"]], d["urban"] = pops(d)

def district_logits(g, draw=None):
    b = bridge[g]; k = b["predictor"]
    if draw is None:
        a, s = logit(anchor[g]), b["slope"]
        x = np.array([d[k + "_eb"] for d in tn])
    else:
        a = logit(anchor[g]) + rng.normal(0, anchor_se[g], N)
        s = b["slope"] + rng.normal(0, b["se"], N)
        x = np.array([d[k + "_eb"] + rng.normal(0, math.sqrt(d[k + "_pv"]), N) for d in tn])  # (D,N)
        a, s = a[None, :], s[None, :]
    lg = a + s * (x - tn_state_nfhs[k] if draw is None else x - tn_state_nfhs[k])
    # re-anchor: population-weighted mean must equal TN's SAMPADA value
    w = np.array([dpop[d["name"]].get(g, dpop[d["name"]]["women_20_59"]) for d in tn])
    w = w[:, None] if draw is not None else w
    target = anchor[g] if draw is None else expit(a)
    shift = 0.0 if draw is None else np.zeros(N)
    for _ in range(30):
        m = (expit(lg + shift) * w).sum(0) / w.sum(0)
        shift = shift + (logit(target) - logit(m))
    return expit(lg + shift)

point = {g: district_logits(g) for g in ALLG}
sims = {g: district_logits(g, draw=True) for g in ALLG}

# ---------------------------------------------------------------- Stage E  micronutrients
def iron_mix(g, A):
    none, mild, ms = [v / 100 for v in ID_BY_GRADE[g]]
    m = MILD[g] / (NAT[g][0] if g in NAT else STATES["India"][GROUPS.index(g)])
    raw = (1 - A) * none + A * (m * mild + (1 - m) * ms)
    nat_A = (NAT[g][0] if g in NAT else STATES["India"][GROUPS.index(g)]) / 100
    nat_raw = (1 - nat_A) * none + nat_A * (m * mild + (1 - m) * ms)
    return raw * (MICRO[g]["iron"][0] / 100) / nat_raw   # calibrate to national Table 2

out = []
for i, d in enumerate(tn):
    P = dpop[d["name"]]
    rec = {"district": d["name"], "census_code": int(d["code"]), "population_2026": round(d["pop"]),
           "urban_share": round(d["urban"], 3),
           "nfhs5": {k: d.get(k) for k in IND},
           "nfhs5_smoothed": {k: round(float(expit(d[k + "_eb"]) * 100), 1) for k in IND},
           "groups": {}}
    totals = {"anaemia": np.zeros(N), "iron": 0.0, "b12": 0.0, "folate": 0.0}
    tot_point = 0.0
    for g in ALLG:
        p = float(point[g][i]); sim = sims[g][i]
        G = {"prevalence": round(p * 100, 1),
             "prevalence_ci": [round(float(np.percentile(sim, 2.5)) * 100, 1), round(float(np.percentile(sim, 97.5)) * 100, 1)]}
        G["iron_def"] = round(float(iron_mix(g, p)) * 100, 1)
        u = d["urban"]
        for m in ("b12", "folate"):
            _, rr, uu = MICRO[g][m]
            G[m + "_def"] = round((1 - u) * rr + u * uu, 1)
        if g in POPG:
            n = P[g]
            G["population"] = round(n)
            G["cases"] = round(p * n)
            G["cases_ci"] = [round(float(np.percentile(sim * n, 2.5))), round(float(np.percentile(sim * n, 97.5)))]
            G["iron_cases"] = round(G["iron_def"] / 100 * n)
            G["b12_cases"] = round(G["b12_def"] / 100 * n)
            G["folate_cases"] = round(G["folate_def"] / 100 * n)
            totals["anaemia"] += sim * n; tot_point += p * n
            for m in ("iron", "b12", "folate"):
                totals[m] += G[m + "_cases"]
        rec["groups"][g] = G
    covered = sum(P[g] for g in POPG)
    rec["covered_population"] = round(covered)
    rec["anaemia_cases"] = round(tot_point)
    rec["anaemia_cases_ci"] = [round(float(np.percentile(totals["anaemia"], 2.5))), round(float(np.percentile(totals["anaemia"], 97.5)))]
    rec["anaemia_rate"] = round(tot_point / covered * 100, 1)
    for m in ("iron", "b12", "folate"):
        rec[m + "_cases"] = round(totals[m])
    rec["_sim_total"] = totals["anaemia"]
    out.append(rec)

state_sim = sum(r.pop("_sim_total") for r in out)
summary = {
    "state_population_2026": TN2026,
    "covered_population": sum(r["covered_population"] for r in out),
    "anaemia_cases": sum(r["anaemia_cases"] for r in out),
    "anaemia_cases_ci": [round(float(np.percentile(state_sim, 2.5))), round(float(np.percentile(state_sim, 97.5)))],
    "iron_cases": sum(r["iron_cases"] for r in out),
    "b12_cases": sum(r["b12_cases"] for r in out),
    "folate_cases": sum(r["folate_cases"] for r in out),
    "by_group": {g: sum(r["groups"][g]["cases"] for r in out) for g in POPG},
}
model = {"fay_herriot": fh,
         "bridge": {g: {k: (round(v, 3) if isinstance(v, float) else v) for k, v in b.items()} for g, b in bridge.items()},
         "anchor_tn": {g: round(anchor[g] * 100, 1) for g in ALLG},
         "assumptions": {"tn_population_2026": TN2026, "age_shares": SHARE, "male_share": MALE,
                         "crude_birth_rate": 0.012, "neff": NEFF, "mc_draws": N}}
import os; os.makedirs(OUT, exist_ok=True)
json.dump({"summary": summary, "districts": out, "model": model,
           "states": {s: dict(zip(GROUPS, v)) for s, v in STATES.items()}},
          open(f"{OUT}/estimates.json", "w"), indent=1)
with open(f"{OUT}/district_estimates.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["district", "population_2026", "anaemia_cases", "ci_low", "ci_high", "anaemia_rate_pct",
                "iron_def_cases", "b12_def_cases", "folate_def_cases"] + [f"{g}_prev_pct" for g in ALLG])
    for r in out:
        w.writerow([r["district"], r["population_2026"], r["anaemia_cases"], *r["anaemia_cases_ci"], r["anaemia_rate"],
                    r["iron_cases"], r["b12_cases"], r["folate_cases"]] + [r["groups"][g]["prevalence"] for g in ALLG])
print(json.dumps(summary, indent=1))
for r in sorted(out, key=lambda r: -r["anaemia_rate"]):
    print(f'{r["district"]:16s} pop {r["population_2026"]:>9,} cases {r["anaemia_cases"]:>9,} {r["anaemia_cases_ci"]} rate {r["anaemia_rate"]}%  child {r["groups"]["child_12_59m"]["prevalence"]} women {r["groups"]["women_20_59"]["prevalence"]}')

# slim copy for the website
import subprocess
subprocess.run([sys.executable, "model/export_web.py", f"{OUT}/estimates.json", f"{OUT}/atlas.json"], check=True)
