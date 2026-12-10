# UIBC claims kit v0.1.2 (frozen)

A small, offline, reproducible test bench for one narrow thing: **whether a claim record is in a shape where someone else could check it.**

It does not test whether a claim is true. It tests the five ways a claim can look like evidence and not be evidence, and it refuses to call the absence of evidence a pass.

v0.1.2 supersedes v0.1.1 and is **frozen**. v0.1.1 stays runnable and its digest stays as published. New work goes in v0.1.3.

## Run it

    python runner.py            # whole corpus
    python runner.py --verbose  # per-record lines
    python controls.py .        # clean run + two negative controls

No network, no dependencies beyond CPython 3.8+.

## Measured on 2026-12-10

    CONFORMANCE OK: 5 files, 48 records, 48 checks, sha256:23ac316a56aba81c1e99eec22cd54d730a12f859b8d60ff152d2407916a3f811

    clean=True  byte-tamper-caught=True  label-forgery-caught=True

## What changed from v0.1.1

The four records that came back `ABSENT` in v0.1.1 because they carried only a run URL now carry **pinned bytes**: the platform's own answer, fetched with the API, reduced to one line and hashed.

    http=200 conclusion=success status=completed name=bench-nightly head=53f8f151

Four runs, four lines, four hashes. The claim "CI is green" is now checkable against a string, not against a link that happens to load.

Family 4 went from 14 to 16 records: `ACCEPT` 3 → 7, `ABSENT` 4 → 1.

The one left `ABSENT` is 363 — the three replies that still have no text from Muse. It stays absent because it still is.

## Verdicts (closed set)

- `ACCEPT` — the record is checkable as stated
- `REFUSE(reason)` — the shape cannot be counted; `reason` from a closed list
- `ABSENT` — the evidence is pointed at and unreachable; **absence is a signal, never a tick**

Anything that fits none of these is refused, never defaulted to `ACCEPT`.

## The five rules

| reason | what it catches |
|---|---|
| `no_binding` | no evidence pointer, or a pointer to empty bytes |
| `absent` | a pointer to something that does not resolve — worth nothing, not clean |
| `digest_mismatch` | a record pinning bytes that are not the bytes returned |
| `self_format` | a claimant proving a claim by their own format instead of a reproduction someone else can run |
| `unread_number` | a number stated in the claim that cannot be read in the evidence text |

## Corpus: 48 records in 5 families

| family | records | what it holds |
|---|---|---|
| `1-binding` | 8 | pointer present, bytes match, third-party reproduction; empty bytes, missing digest |
| `2-absence` | 8 | unreachable links, reachable links, numbers that cannot be read |
| `3-self-format` | 8 | claimant vs outsider, format vs reproduction, precedence between rules |
| `4-ledger-real` | 16 | **our own ledger items, one record each**, including four runs now pinned to platform bytes |
| `5-numbers` | 8 | 143/146, 96/384, 0.9961, 29/38, dates, money, digests |

Family 4 tally: `ACCEPT` 7, `ABSENT` 1 (363), `REFUSE/self_format` 3 (406, 410, kit's own digest), `REFUSE/no_binding` 5 (368, 367, 282, Lucas letter, 375 which is the same run as 377 and must not be counted twice).

Two of the seven `ACCEPT` still rest on outside artefacts (the AER-1 output, GitHub's own answer). The kit still refuses three of our own items for citing ourselves.

## Negative controls

1. **Change one byte** → the hash gate stops the run.
2. **Change a label** — flip `bind-02` from `REFUSE/no_binding` to `ACCEPT`, then forge `index.json` (per-file hashes *and* the evaluated-set digest) so the gate passes → the runner still reads the record's shape and reports `CONFORMANCE FAILED: bind-02: expected ACCEPT/None, got REFUSE/no_binding`.

Both red on 2026-12-10.

## What this kit does not do

- It covers no standards body's requirements; it is not a conformance claim for ITU, IETF, W3C or anyone.
- It verifies shape, not truth. A pinned `conclusion=success` line says the platform reported success, not that the tests were any good.
- **No outside party has run it. That count is 0.** Until someone who is not us runs `python runner.py` and posts the digest, the kit is our own format — exactly what rule `self_format` refuses.
- There is no public scoreboard. Opening one is a publication decision, not an engineering one.

## Files

    runner.py       five rules, closed verdict set, digest self-check
    controls.py     clean run + byte tamper + label forgery
    index.json      manifest: counts, per-file sha256, evaluated-set digest, algorithm
    vectors/1-binding.json
    vectors/2-absence.json
    vectors/3-self-format.json
    vectors/4-ledger-real.json
    vectors/5-numbers.json

## 0.2.0 — the row remembers which maintainer list judged it

`receipt_check.py` v1 decided "is this a maintainer's own dry run?" by reading
`trust/maintainers.json` **as it is now**. That answer is rewritable: add an account to
the list and yesterday's outside runner silently becomes a maintainer, with the ledger
untouched. A standing word without a list digest is an assertion without a source.

- the v2 row carries `judged_against=<sha256_16 of trust/maintainers.json at the time
  the row was written>`:

      uibc-kit-check v2 kit=0.2.0 digest=3d9a8b32ffd437fe records=48 verdict=OK actor=<login> judged_against=<16hex> history=checked

- `--check-ledger ledger.jsonl` walks every version of the list in
  `trust/maintainers-history.jsonl`; a row citing a digest that was never committed is
  refused (check 7), not explained away
- a list edit that flips someone's standing returns `list changed after the row was
  written`, kept separate from `own dry run`: the first asks you to read the list, the
  second to read the row
- an empty ledger prints `0 rows -- no receipt from anyone has arrived`; empty and
  unreadable must not look the same

Vectors are unchanged from 0.1.3, so the evaluated-set digest stays
`sha256:3d9a8b32ffd437fe…`. The change is in the gate, not the records — checkable:
`python runner.py` still prints 48 records / 48 checks.

Self-test 8 → 11 cases; three negative controls are in the round report (an outsider
promoted into the list, an empty ledger, a ledger holding our own dry run).

**What this still does not prove**: the digest says *which* list judged the row, not
that the list is honest — the list is edited by the same hands. Outside runs of this
kit: **0**. No outside receipt has arrived, so `--check-ledger` has only ever seen
synthetic rows.

## 0.3.0 — the row also says when and where it ran

v2 closed one rewrite (promoting an outsider into the list after the fact). It left two
cheap ones open:

- **a row with no time can be copied forward forever.** A receipt is a claim about a run;
  the day it was written is part of that claim.
- **a row with no environment cannot be compared with anything.** `cp313-linux-x86_64` and
  `cp27-win32` are not the same run, and a receipt that does not say which one it was is
  not a run you can check.

So a v3 row carries `ran_at=<YYYY-MM-DDTHH:MMZ>` and `env=<cpXXX-os-arch>`:

    uibc-kit-check v3 kit=0.3.0 digest=3d9a8b32ffd437fe records=48 verdict=OK actor=<login> judged_against=<16hex> ran_at=<YYYY-MM-DDTHH:MMZ> env=<cpXXX-os-arch> history=checked

and the gate refuses rows that are **impossible**, not merely unusual:

| refused | why |
|---|---|
| `ran_at` in the future | a row cannot come back from tomorrow |
| `ran_at` before `frozen_at` (2026-12-10) | the run cannot have used this tree |
| `env` naming an interpreter below 3.8, or no interpreter at all | the environment tag has to be a real one |

What this catches: a row manufactured after the fact from a template, which is how a copied
row actually fails. What it does **not** catch: a stranger who lies about their own machine.
The tag is a declaration, not a proof — nothing in a text line can be a proof of where it
came from. If you want that, it has to be signed, and signing only moves the question to
whose key.

Self-test 11 → 14 cases; `cases_ext.py` still 4/4 (list deleted, history deleted, outsider
promoted, non-JSON ledger row). Vectors unchanged, so the evaluated-set digest stays
`sha256:3d9a8b32ffd437fe…`.

**Outside receipts so far: 0.** Three people have been asked; none has pasted a line yet.

## 0.3.1 — a green suite is not evidence until you break the gate and watch it go red

On 2026-12-10 this repo shipped a gate whose `env` regex could not match `cp313`. Every normal
line was rejected on shape, so twelve of fourteen self-test cases "passed" for the wrong
reason: the cases expecting `False` got `False`. **The suite was green and the gate was
broken.** Nothing in the suite could see it.

`mutate.py` is the answer. It applies three mutants to a throwaway copy and requires the suite
to notice each one:

| mutant | what it does | must be killed by |
|---|---|---|
| `always-accept` | `check()` returns True for everything | every case expecting False |
| `always-refuse` | `check()` returns False for everything | every case expecting True |
| `ignore-actor` | drops the maintainer test, so own dry runs become outside | the own-dry-run cases |

    python mutate.py            # 3/3 mutants killed

A survivor would mean the cases do not constrain that behaviour — decorative tests. This is
not a new idea: mutation scoring is standard, and the neighbouring bench applies it to its
own checker. What is new here is that it is applied to **the receipt gate itself**, which is
the part that decides what counts as evidence. A gate nobody has tried to break is a gate
whose green means nothing.

## 0.3.2 — the mutation test found a line of dead code, and it was ours

`mutate.py` grew from three mutants to six. The first run of the new three produced a
survivor:

    SURVIVED  env-floor-dropped   <- the suite does not constrain this

Cause: the `env` pattern only allowed `cp3[0-9]{1,2}`, so `cp27-win32` never reached the
`python < 3.8` test. That test could not fail, because nothing below 3.8 could get past the
pattern. **A line that cannot fail is not a check, it is decoration** — the same species of
error as the `cp313` regex that made a whole suite green over a broken gate.

Fix: the pattern now accepts any `cp<digits>` and the version floor is what refuses it, so a
Python 2 runner gets the honest reason (`below the kit floor 3.8`) instead of a confusing
"does not match the line shape". Six mutants, six killed:

| mutant | killed by |
|---|---|
| `always-accept` | cases expecting False |
| `always-refuse` | cases expecting True |
| `ignore-actor` | the own-dry-run case |
| `ran-at-unchecked` | the future-date case |
| `env-floor-dropped` | the `cp27` case |
| `judged-against-unchecked` | the invented-digest case |

Two of them (`ignore-actor`, `env-floor-dropped`) are killed only by the self-test; the four
`cases_ext.py` cases do not touch those behaviours. Reported, not hidden.

## 0.3.3 — the `env` field was a string we typed, not a fact we read

Emitting a receipt on a Windows box printed `env=cp313-linux-x86_64`. The tag came from a
literal default, not from the interpreter that ran. Every row this kit ever emitted therefore
carried an environment nobody measured — and `env` is the field I added in 0.3.0 precisely so
two runs could be told apart.

It is the third instance of one mistake in three versions: 0.3.1 shipped a regex that could
not match the interpreter it ran on; 0.3.2 shipped a version floor that unreachable input
could never reach; 0.3.3 finds a measured-looking field that was typed. **A field that is typed
is not a field that is checked**, and a suite that never compares it to reality will not say so.

Fix: `detect_env()` reads `sys.version_info`, `sys.platform` and `platform.machine()`; the
`--env` default is `None`, so the only way to get a tag is to detect it or state it. The
self-test now asserts that what `--emit` prints equals what `detect_env()` returns, that it
carries this interpreter's `cpXY`, and that its OS token is this `sys.platform`. Seventh mutant
`env-not-detected` restores the hardcoded literal; it is killed by that assertion.

What this still cannot do: prove the stranger's machine was what the tag says. Detection only
guarantees the row was produced by *some* interpreter that called `detect_env()` — a forger
can type the tag by hand. The floor and the shape are the only teeth; the rest is a claim.
