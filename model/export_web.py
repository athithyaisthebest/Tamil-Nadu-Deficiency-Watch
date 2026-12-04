"""Write a slim data/atlas.json (only the fields the website uses) from data/estimates.json."""
import json, sys
src = sys.argv[1] if len(sys.argv) > 1 else "data/estimates.json"
dst = sys.argv[2] if len(sys.argv) > 2 else "data/atlas.json"
E = json.load(open(src))
KEEP_G = ["prevalence", "prevalence_ci", "cases", "cases_ci", "population", "iron_def", "iron_cases", "b12_def", "b12_cases", "folate_cases"]
out = {"summary": E["summary"], "states": E["states"], "districts": [{
    "district": d["district"], "census_code": d["census_code"], "population_2026": d["population_2026"],
    "anaemia_cases": d["anaemia_cases"], "anaemia_cases_ci": d["anaemia_cases_ci"], "anaemia_rate": d["anaemia_rate"],
    "iron_cases": d["iron_cases"], "b12_cases": d["b12_cases"], "folate_cases": d["folate_cases"],
    "nfhs5": {"women": d["nfhs5"]["women"]}, "nfhs5_smoothed": {"women": d["nfhs5_smoothed"]["women"]},
    "groups": {g: {k: v for k, v in G.items() if k in KEEP_G} for g, G in d["groups"].items() if g != "wra_15_49"},
} for d in E["districts"]]}
json.dump(out, open(dst, "w"), separators=(",", ":"))
print("wrote", dst)
