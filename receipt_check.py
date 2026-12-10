#!/usr/bin/env python3
"""Receipt gate for the UIBC claims kit — v2: the row remembers which list judged it.

v1 answered "is this a maintainer's own dry run?" by looking at the maintainer list
*as it is now*. That answer can be rewritten: add an account to the list and
yesterday's outside runner becomes a maintainer, with the ledger untouched. The
digest of the list is the only thing between a standing word and an unsourced claim.

So a v2 row carries `judged_against=<sha256_16 of trust/maintainers.json at the time
the row was written>`, and `--check-ledger` walks every version of that file recorded
in trust/maintainers-history.jsonl. A row whose judged_against is not in that history
was written against a list that never existed — refused.

Line format (v2, one line, <=400 chars):

    uibc-kit-check v2 kit=0.2.0 digest=3d9a8b32ffd437fe records=48 verdict=OK actor=<login> judged_against=<sha256_16> history=checked

Usage:
    python receipt_check.py --line "<line>" --actor <login> [--json]
    python receipt_check.py --emit <login>
    python receipt_check.py --check-ledger ledger.jsonl
    python receipt_check.py --selftest

Exit 0 = accepted / ledger clean; 1 = refused / ledger has a red row; 2 = bad usage.
No code from a receipt is ever executed.
"""
import argparse
import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
MAINT_FILE = os.path.join(HERE, "trust", "maintainers.json")
MAINT_HISTORY = os.path.join(HERE, "trust", "maintainers-history.jsonl")
PAT = re.compile(
    r"^uibc-kit-check v2 kit=(?P<kit>[0-9A-Za-z.]+) digest=(?P<digest>[0-9a-f]{16}) "
    r"records=(?P<records>\d+) verdict=(?P<verdict>OK|FAILED) actor=(?P<actor>[A-Za-z0-9-]{1,39}) "
    r"judged_against=(?P<against>[0-9a-f]{16}) history=checked$")


def sha16(maint_file=None):
    maint_file = maint_file or MAINT_FILE
    return hashlib.sha256(open(maint_file, "rb").read()).hexdigest()[:16]


def read_maintainers(maint_file=None):
    """Missing list is not "nobody is a maintainer" — it is "everyone is us"."""
    maint_file = maint_file or MAINT_FILE
    if not os.path.exists(maint_file):
        return None
    return json.load(open(maint_file, encoding="utf-8"))


def kit_index(kit_dir):
    idx = json.load(open(os.path.join(kit_dir, "index.json"), encoding="utf-8"))
    acc = []
    for f in sorted(idx["files"], key=lambda x: x["path"]):
        raw = open(os.path.join(kit_dir, f["path"].replace("/", os.sep)), "rb").read()
        if hashlib.sha256(raw).hexdigest() != f["sha256"]:
            return idx, None
        acc.append("%s\0%s\n" % (f["path"], f["sha256"]))
    return idx, hashlib.sha256("".join(acc).encode()).hexdigest()


def history(path=None):
    path = path or MAINT_HISTORY
    out = {}
    if not os.path.exists(path):
        return out
    for ln in open(path, encoding="utf-8"):
        ln = ln.strip()
        if ln:
            row = json.loads(ln)
            out[row["digest"]] = row
    return out


def check(line, actor, kit_dir, maint_file=None, history_file=None):
    """Returns (ok, rationale_list, standing)."""
    maint_file = maint_file or MAINT_FILE
    history_file = history_file or MAINT_HISTORY
    why = []
    if not isinstance(line, str) or len(line) > 400:
        return False, ["1 shape: line missing or longer than 400 chars"], "none"
    m = PAT.match(line.strip())
    if not m:
        return False, ["1 shape: does not match `uibc-kit-check v2 ...`"], "none"
    why.append("1 shape: ok")
    n = int(m.group("records"))
    if not (1 <= n <= 200):
        return False, why + ["2 counts: records=%d outside 1..200" % n], "none"
    why.append("2 counts: ok (%d)" % n)

    idx, digest = kit_index(kit_dir)
    if digest is None:
        return False, why + ["3 tree: a vector file no longer matches index.json"], "none"
    if m.group("verdict") == "OK" and n != idx["records"]:
        return False, why + ["3 verdict: OK but records=%d, kit has %d" % (n, idx["records"])], "none"
    why.append("3 verdict: ok")

    if m.group("digest") != digest[:16]:
        return False, why + ["4 digest: line says %s, tree gives %s" % (m.group("digest"), digest[:16])], "none"
    why.append("4 digest: ok")
    if m.group("kit") != idx["kit_version"]:
        return False, why + ["5 kit: line says %s, tree is %s" % (m.group("kit"), idx["kit_version"])], "none"
    why.append("5 kit: ok (%s)" % idx["kit_version"])
    if actor != m.group("actor"):
        return False, why + ["6 actor: line names %s, caller is %s" % (m.group("actor"), actor)], "none"
    why.append("6 actor: ok (%s)" % actor)

    maint = read_maintainers(maint_file)
    if maint is None:
        return False, why + ["7 list: trust/maintainers.json is missing — with no list to check against, "
                            "every receipt counts as ours, never as outside"], "own dry run"
    hist = history(history_file)
    if not hist:
        return False, why + ["7 judged_against: no list history is present, so %s cannot be confirmed — "
                            "unchecked, not outside" % m.group("against")], "unchecked"
    snap = hist.get(m.group("against"))
    if snap is None:
        return False, why + ["7 judged_against: %s is not a version of the maintainer list this kit "
                            "ever committed — the row cites a list that never existed" % m.group("against")], "none"
    why.append("7 judged_against: ok (list v%s, %s)" % (snap.get("version"), m.group("against")))

    if actor in snap.get("maintainers", []):
        return False, why + ["8 standing: judged by list v%s, %s maintains this kit — own dry run, "
                            "never outside" % (snap.get("version"), actor)], "own dry run"
    why.append("8 standing: outside (per list v%s)" % snap.get("version"))

    now = sha16(maint_file=maint_file)
    if now != m.group("against"):
        cur = maint
        if actor in cur.get("maintainers", []):
            return False, why + ["9 list moved: outside when written; current list %s makes %s a "
                                "maintainer — the list changed after the row was written" % (now, actor)], "list changed"
        why.append("9 list moved: list is now %s; standing unchanged" % now)
    else:
        why.append("9 list moved: no (list is %s)" % now)
    return True, why, "outside"


def expected_line(kit_dir, actor, maint_file=None):
    idx, digest = kit_index(kit_dir)
    return "uibc-kit-check v2 kit=%s digest=%s records=%d verdict=OK actor=%s judged_against=%s history=checked" % (
        idx["kit_version"], digest[:16], idx["records"], actor, sha16(maint_file=maint_file))


def check_ledger(path, kit_dir):
    rows, bad = [], []
    for i, x in enumerate(open(path, encoding="utf-8"), 1):
        if not x.strip():
            continue
        try:
            rows.append(json.loads(x))
        except Exception:
            bad.append(i)
    if bad:
        for i in bad:
            print("line %d is not JSON - refused by line number" % i)
        return 1
    if not rows:
        print("0 rows -- no receipt from anyone has arrived")
        return 0
    red = 0
    for i, r in enumerate(rows, 1):
        line = r.get("line", "")
        actor = r.get("actor") or (line.split("actor=")[-1].split()[0] if "actor=" in line else "")
        ok, why, standing = check(line, actor, kit_dir)
        if standing == "list changed":
            print("%3d %-12s %s  <- list changed after the row; look at the list, not the row" % (i, standing, line[:100]))
        elif ok:
            print("%3d %-12s %s" % (i, standing, line[:100]))
        else:
            red += 1
            print("%3d %-12s %s" % (i, standing, line[:100]))
            for w in why:
                if not w.startswith(("1 ", "2 ", "3 ", "4 ", "5 ", "6 ")):
                    print("        ", w)
    print("%d rows, %d red" % (len(rows), red))
    return 0 if red == 0 else 1


def selftest(kit_dir):
    good = expected_line(kit_dir, "outside-runner")
    own = expected_line(kit_dir, "zhaoxinghua09-cell")
    cur16 = good.split("judged_against=")[1][:16]
    old = sorted(d for d in history() if d != cur16)
    cases = [
        ("clean outside receipt", good, "outside-runner", True),
        ("own dry run", own, "zhaoxinghua09-cell", False),
        ("digest wrong", good.replace("digest=" + good.split("digest=")[1][:16], "digest=" + "0" * 16), "outside-runner", False),
        ("record count wrong", good.replace("records=48", "records=47"), "outside-runner", False),
        ("v1 line rejected", good.replace(" v2 ", " v1 "), "outside-runner", False),
        ("history token removed", good.replace(" history=checked", ""), "outside-runner", False),
        ("actor mismatch", good.replace("actor=outside-runner", "actor=someone-other"), "outside-runner", False),
        ("verdict invented", good.replace("verdict=OK", "verdict=PROBABLY"), "outside-runner", False),
        ("judged_against invented", good.replace(cur16, "f" * 16), "outside-runner", False),
        ("too long", good + " " + "x" * 400, "outside-runner", False),
    ]
    if old:
        d = old[0]
        line = good.replace(cur16, d)
        cases.append(("row written before the list moved", line, "outside-runner", True))
    ok = 0
    for name, line, actor, want in cases:
        got, why, standing = check(line, actor, kit_dir)
        passed = (got == want)
        ok += 1 if passed else 0
        print("  %-4s %-32s got=%-5s want=%-5s standing=%s" % ("ok" if passed else "FAIL", name, got, want, standing))
        if not passed:
            for w in why:
                print("        ", w)
    print("%d/%d selftest" % (ok, len(cases)))
    return 0 if ok == len(cases) else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--line")
    ap.add_argument("--actor")
    ap.add_argument("--kit", default=HERE)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--emit", metavar="ACTOR")
    ap.add_argument("--check-ledger", metavar="LEDGER")
    a = ap.parse_args()
    if a.emit:
        print(expected_line(a.kit, a.emit))
        return 0
    if a.selftest:
        return selftest(a.kit)
    if a.check_ledger:
        return check_ledger(a.check_ledger, a.kit)
    if not (a.line and a.actor):
        sys.stderr.write("usage: --line ... --actor ... | --emit ACTOR | --check-ledger F | --selftest\n")
        return 2
    ok, why, standing = check(a.line, a.actor, a.kit)
    if a.json:
        print(json.dumps({"accepted": ok, "standing": standing, "checks": why}, ensure_ascii=False))
    else:
        for w in why:
            print("  ", w)
        print("VERDICT:", "ACCEPTED standing=%s" % standing if ok else "REFUSED standing=%s" % standing)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())