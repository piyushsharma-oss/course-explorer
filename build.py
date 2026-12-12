"""Merge ASC running-course data and grading statistics into a single self-contained index.html.

Usage: python3 build.py courses.json [grades.json]
"""
import json, re, sys, os
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
GP = {"AA": 10, "AP": 10, "AB": 9, "BB": 8, "BC": 7, "CC": 6, "CD": 5, "DD": 4, "FF": 0, "FR": 0, "DX": 0}
MEET = re.compile(r"(Mon|Tue|Wed|Thu|Fri|Sat)-([A-Za-z0-9]+)-(\d\d:\d\d):\d\d-(\d\d:\d\d):\d\d")
TERM_NAME = {"1": "Autumn", "2": "Spring"}


def cat_of(c):
    if "HASMED" in c: return "HASMED"
    if "STEM" in c: return "STEM"
    if "Advanced" in c: return "Advanced"
    return "Other"


def instructors(s):
    names = [n.strip() for n in re.split(r"(?:(?<=[a-z.)\]])|^)\s*[IAC] - ", s) if n.strip().strip("-").strip()]
    return list(dict.fromkeys(names))


def slot_label(s):
    s = s or ""
    labs = [l for _, l, _, _ in MEET.findall(s)]
    lab = [l for l in labs if re.fullmatch(r"L\d|LX", l)]
    if lab: return "/".join(dict.fromkeys(lab))
    m = re.match(r"^\s*([A-Z0-9]+?)(?=\s|Mon-|Tue-|Wed-|Thu-|Fri-|Sat-|$)", s)
    if not m: return ""
    tok = m.group(1)
    if tok == "X":
        subs = set(labs)
        if subs and not subs <= {"X1", "X2", "X3"}:
            return "/".join(sorted(subs))
    return tok


def summarize(terms):
    tot = defaultdict(int)
    per = []
    for key in sorted(terms, reverse=True):
        cnt = terms[key]
        n = sum(v for k, v in cnt.items() if k in GP)
        if not n: continue
        s = sum(GP[k] * v for k, v in cnt.items() if k in GP)
        nine = cnt.get("AA", 0) + cnt.get("AP", 0) + cnt.get("AB", 0)
        y, t = key.split("-")
        label = f"{TERM_NAME.get(t, t)} {int(y) + (1 if t == '2' else 0)}"
        per.append({"t": label, "n": n, "avg": round(s / n, 2), "p9": round(100 * nine / n), "cnt": cnt})
        for k, v in cnt.items(): tot[k] += v
    n = sum(v for k, v in tot.items() if k in GP)
    if not n: return None
    s = sum(GP[k] * v for k, v in tot.items() if k in GP)
    nine = tot.get("AA", 0) + tot.get("AP", 0) + tot.get("AB", 0)
    return {"n": n, "avg": round(s / n, 2), "p9": round(100 * nine / n),
            "pAA": round(100 * (tot.get("AA", 0) + tot.get("AP", 0)) / n), "cnt": dict(tot), "terms": per}


def clean(s):
    return re.sub(r"\s+", " ", (s or "").replace(";", " ")).strip()


def programs(s):
    s = clean(s)
    return [p.strip() for p in re.split(r"-\s(?=[A-Z])", s) if p.strip()]


def attach_requirements(courses):
    """Add credits, prerequisite/equivalence rules (ASC Course Prerequisites) and
    registration restrictions (ASC Running Courses) to each course."""
    pre_path = os.path.join(HERE, "prereq.json")
    res_path = os.path.join(HERE, "restrictions.json")
    pre = json.load(open(pre_path)) if os.path.exists(pre_path) else []
    res = json.load(open(res_path)) if os.path.exists(res_path) else {}
    for row in pre:
        code = row[0].strip()
        c = courses.get(code)
        if not c: continue
        try: c["cr"] = float(row[2])
        except ValueError: pass
        rule = {"kind": "equivalent" if row[3].startswith("equiv") else "prerequisite",
                "need": clean(row[4]), "depts": clean(row[5]), "progs": programs(row[6]),
                "consent": clean(row[7]), "remark": clean(row[8]) if len(row) > 8 else ""}
        rules = c.setdefault("req", [])
        if rule not in rules: rules.append(rule)
    for code, rows in res.items():
        c = courses.get(code)
        if c: c["rules"] = [r.split("|") for r in rows]


def main():
    rows = json.load(open(sys.argv[1]))
    grades = json.load(open(sys.argv[2])) if len(sys.argv) > 2 and os.path.exists(sys.argv[2]) else {}
    courses = {}
    for r in rows:
        c = courses.setdefault(r["code"], {
            "code": r["code"], "name": r["name"], "type": r["type"], "cat": cat_of(r["cat"]),
            "dept": r["dept"], "secs": [], "instr": [], "restricted": False, "tags": []})
        t = cat_of(r["cat"])
        if t != "Other" and t not in c["tags"]: c["tags"].append(t)
        if c["cat"] == "Other" and t != "Other": c["cat"] = t
        c["restricted"] |= "Restrictions" in (r.get("restr") or "")
        meets = [{"d": d, "lab": l, "s": a, "e": b} for d, l, a, b in MEET.findall(r["slot"] or "")]
        sec = {"slot": slot_label(r["slot"]), "m": meets, "div": r.get("div", ""),
               "lim": r.get("limit", ""), "instr": instructors(r.get("instr", ""))}
        key = (sec["slot"], tuple((m["d"], m["s"]) for m in meets), sec["div"])
        if key not in {(s["slot"], tuple((m["d"], m["s"]) for m in s["m"]), s["div"]) for s in c["secs"]}:
            c["secs"].append(sec)
        for i in sec["instr"]:
            if i not in c["instr"]: c["instr"].append(i)
    for code, c in courses.items():
        c["g"] = summarize(grades.get(code, {}))
    attach_requirements(courses)
    cm_path = os.path.join(HERE, "cminds.json")
    if os.path.exists(cm_path):
        cm = {k.replace(" ", "").upper(): v for k, v in json.load(open(cm_path)).items()}
        for code, c in courses.items():
            b = cm.get(code.replace(" ", "").upper())
            if b: c["cm"] = b
    data = sorted(courses.values(), key=lambda c: c["code"])
    html = open(os.path.join(HERE, "template.html")).read()
    html = html.replace("/*__DATA__*/null", json.dumps(data, separators=(",", ":")))
    open(os.path.join(HERE, "index.html"), "w").write(html)
    with_g = sum(1 for c in data if c["g"])
    print(f"{len(data)} courses, {with_g} with grade history -> index.html")


main()
