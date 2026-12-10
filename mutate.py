#!/usr/bin/env python3
"""Mutation check: a green self-test means nothing until you break the checker and watch it go red.

The failure this catches is not a bug in the gate — it is a **vacuous test suite**. On
2026-12-10 this repo shipped a gate whose `env` regex could not match `cp313`. Every normal
line was rejected on shape, so twelve of fourteen self-test cases "passed" for the wrong
reason: the cases that expect False got False. The suite was green and the gate was broken.

Three mutants, applied to a throwaway copy each time:

  always-accept   check() returns True for everything
  always-refuse   check() returns False for everything
  ignore-actor    check() forgets the maintainer test (own dry run becomes outside)

A mutant is *killed* when at least one case changes its verdict. A mutant that survives means
the cases do not actually constrain that behaviour — the suite is decorative there.

    python mutate.py            run all three
    python mutate.py --json     same, machine-readable
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
PY = sys.executable
MUTANTS = {
    "always-accept": ('    why.append("1 shape: ok")', '    return True, ["1 shape: ok"], "outside"\n    why.append("1 shape: ok")'),
    "always-refuse": ('    why.append("1 shape: ok")', '    return False, ["1 shape: ok"], "none"\n    why.append("1 shape: ok")'),
    "ignore-actor": ('    if actor in snap.get("maintainers", []):', '    if False:'),
    "ran-at-unchecked": ('    if ran > now + datetime.timedelta(days=1):', '    if False:'),
    "env-floor-dropped": ('    if (major, minor) < (3, 8):', '    if False:'),
    "judged-against-unchecked": ('    snap = hist.get(m.group("against"))', '    snap = hist.get(m.group("against")) or next(iter(hist.values()))'),
    "env-not-detected": ('    env = env or detect_env()', '    env = env or "cp313-linux-x86_64"'),
}


def run(kit, cmd):
    p = subprocess.run([PY] + cmd, cwd=kit, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    return p.returncode, p.stdout + p.stderr


def baseline(kit):
    out = {}
    for name, cmd in [("selftest", ["receipt_check.py", "--selftest"]),
                      ("extended", ["cases_ext.py"])]:
        rc, txt = run(kit, cmd)
        out[name] = (rc, txt)
    return out


def main():
    as_json = "--json" in sys.argv
    base = baseline(HERE)
    results = []
    for name, (old, new) in MUTANTS.items():
        d = tempfile.mkdtemp(prefix="uibc-mut-")
        k = os.path.join(d, "kit")
        shutil.copytree(HERE, k)
        p = os.path.join(k, "receipt_check.py")
        src = open(p, encoding="utf-8").read()
        if old not in src:
            results.append({"mutant": name, "killed": None, "reason": "anchor not found"})
            shutil.rmtree(d, ignore_errors=True)
            continue
        open(p, "w", encoding="utf-8", newline="\n").write(src.replace(old, new, 1))
        killed, detail = False, []
        for suite, cmd in [("selftest", ["receipt_check.py", "--selftest"]),
                           ("extended", ["cases_ext.py"])]:
            rc, txt = run(k, cmd)
            base_rc = base[suite][0]
            changed = (rc != base_rc)
            if not changed:
                # same exit code: look for FAIL lines appearing where there were none
                base_fail = base[suite][1].count("FAIL")
                changed = txt.count("FAIL") > base_fail
            if changed:
                killed = True
            detail.append({"suite": suite, "base_rc": base_rc, "mutant_rc": rc, "moved": changed})
        results.append({"mutant": name, "killed": killed, "detail": detail})
        shutil.rmtree(d, ignore_errors=True)

    if as_json:
        print(json.dumps({"base": {k: v[0] for k, v in base.items()}, "mutants": results},
                         ensure_ascii=False, indent=2))
    else:
        print("baseline: selftest rc=%s, extended rc=%s" % (base["selftest"][0], base["extended"][0]))
        for r in results:
            tag = "KILLED " if r["killed"] else "SURVIVED"
            print("  %-8s %-14s %s" % (tag, r["mutant"], "" if r["killed"] else "<- the suite does not constrain this"))
            for dd in r.get("detail", []):
                print("        %-9s rc %s -> %s  %s" % (dd["suite"], dd["base_rc"], dd["mutant_rc"],
                                                        "moved" if dd["moved"] else "unchanged"))
        n = len([r for r in results if r["killed"]])
        print("%d/%d mutants killed" % (n, len(results)))
    return 0 if all(r["killed"] for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())