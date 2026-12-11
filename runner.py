#!/usr/bin/env python3
"""UIBC claims kit — reference runner (v0.7.2).

What this checks: a *claim record* — the thing a seat wants counted as evidence —
against four rules taken from our own doctrine, and nothing else. It does not
check whether the claim is true; it checks whether the claim is in a shape where
truth could be checked by someone else.

  R1 no_binding      a claim with no evidence pointer is refused
  R2 absent          evidence that is pointed at but not reachable is ABSENT,
                     not PASS — absence is a signal, never a tick
  R3 digest_mismatch a claim that pins bytes must pin the bytes we get back
  R4 self_format     a claimant may not prove a claim by their own format
  R5 unread_number   every number a claim states must be readable in its evidence

Verdicts are a closed set: ACCEPT / REFUSE(reason) / ABSENT.
A record that cannot be placed in the set is refused, never defaulted to ACCEPT.

Usage:
    python runner.py            # run the corpus named by index.json
    python runner.py --verbose
"""
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

ACCEPT = ("ACCEPT", None)
ABSENT = ("ABSENT", "evidence pointed at but not reachable")


def _sha(s):
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def verdict(rec):
    ev = rec.get("evidence") or {}
    by = rec.get("by") or {}
    proof = rec.get("proof") or {}

    # R1
    if not ev or ev.get("kind") in (None, "none"):
        return ("REFUSE", "no_binding")
    # R2
    if ev.get("kind") == "url" and not ev.get("reachable", False):
        return ABSENT
    # R3
    if ev.get("kind") == "bytes":
        body = ev.get("body")
        if not isinstance(body, str) or ev.get("sha256") != _sha(body):
            return ("REFUSE", "digest_mismatch")
        if not body.strip():
            return ("REFUSE", "no_binding")
    # R4
    if by.get("role") == "claimant" and proof.get("kind") == "format":
        return ("REFUSE", "self_format")
    # R5
    text = ev.get("body") or ""
    for n in rec.get("numbers") or []:
        if str(n) not in text:
            return ("REFUSE", "unread_number")
    return ACCEPT


def main(argv):
    verbose = "--verbose" in argv
    idx = json.load(open(os.path.join(HERE, "index.json"), encoding="utf-8"))
    total_checks = 0
    fails = []
    acc = []
    for f in sorted(idx["files"], key=lambda x: x["path"]):
        p = os.path.join(HERE, f["path"])
        raw = open(p, "rb").read()
        got_hash = hashlib.sha256(raw).hexdigest()
        if got_hash != f["sha256"]:
            fails.append("%s: bytes differ from index" % f["path"])
            continue
        acc.append("%s\0%s\n" % (f["path"], got_hash))
        doc = json.loads(raw.decode("utf-8"))
        for rec in doc["records"]:
            total_checks += 1
            got, reason = verdict(rec)
            want = rec["expected_verdict"]
            want_reason = rec.get("expected_reason")
            ok = got == want and (want != "REFUSE" or reason == want_reason)
            if verbose:
                print("  %-4s %-34s got=%s/%s want=%s/%s" % ("ok" if ok else "FAIL", rec["id"], got, reason, want, want_reason))
            if not ok:
                fails.append("%s: expected %s/%s, got %s/%s" % (rec["id"], want, want_reason, got, reason))
    # sha256_extra pins the gates and pages around the corpus. Until 2026-12-11
    # nothing read it, so four doc/version commits left five of its hashes stale
    # while every gate stayed green. A pin nobody checks is a comment.
    pins = idx.get("sha256_extra")
    if not isinstance(pins, dict) or not pins:
        fails.append("sha256_extra missing or empty: no pin is not a pass")
        pins = {}
    for required in ("runner.py", "check_all.py", "receipt_check.py", "cases_ext.py",
                     "coverage.py", "mutate.py", "test_ed25519.py", "ed25519_ref.py"):
        if required not in pins:
            fails.append("%s: gate not pinned in sha256_extra" % required)
    for path, want in sorted(pins.items()):
        p = os.path.realpath(os.path.join(HERE, path))
        if os.path.commonpath([p, os.path.realpath(HERE)]) != os.path.realpath(HERE):
            fails.append("%s: sha256_extra path escapes the kit dir" % path)
        elif not os.path.isfile(p):
            fails.append("%s: pinned in sha256_extra but missing" % path)
        elif hashlib.sha256(open(p, "rb").read()).hexdigest() != want:
            fails.append("%s: bytes differ from index sha256_extra (stale pin or edited file)" % path)
    digest = hashlib.sha256("".join(acc).encode("utf-8")).hexdigest()
    print("files: %d  records: %d  checks: %d" % (len(acc), total_checks, total_checks))
    print("evaluated-set digest: sha256:" + digest)
    if idx.get("evaluated_set_digest", "").split(":")[-1] != digest:
        fails.append("evaluated-set digest does not match index")
    if fails:
        print("SHAPE CHECK FAILED:")
        for f in fails:
            print("  -", f)
        return 1
    print("SHAPE CHECK: %d files, %d records, %d checks, no truth claim, sha256:%s" % (len(acc), total_checks, total_checks, digest))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))