#!/usr/bin/env python3
"""validate_workbench.py - fail-closed consistency checks for the agent workbench.

Run from the repository root (or pass --repo). Stdlib only.

Checks, per published batch and across batches:
  schema     batch.json fields, status enum, public_path, prompt.txt == worker_prompt
  briefing   worker_prompt carries the mandatory briefing (self-ID bullet warns if absent)
  evidence   evidence_manifest refs resolve to files in this repository
  returns    listed returns exist; unlisted files in returns/ are flagged
  current    CURRENT.md lists exactly the published batches, with statuses that
             match batch.json
  names      candidate addresses that already carry a different name in the
             public v1.1 map/XML are rejected (candidate sets must not contain
             already-identified functions unless the prompt says the name is
             under challenge)
  occupied   "OCCUPIED by PROVEN <name>" claims are cross-checked against the
             public map (conflict = fail; absent = info, private-ledger-only)
  xbuild     cross_build_match offsets are asserted against the published beta2
             bytes (exact matches must be exact; relocation-tolerant kinds must
             diff only in dword-shaped runs)
  collide    the same candidate address offered to different symbols (except
             within one card whose research_contract declares them all as
             component_members) in
             different ACTIVE batches is rejected
  extents    candidate "extent N" values are compared with the v1.1 XML
             (ADDRESS_RANGE END is inclusive: size = END - START + 1)

Exit code 0 = no failures (warnings allowed unless --strict), 1 = failures.
"""
import argparse
import json
import re
import sys
from pathlib import Path

V11_BASE = 0x10000
STATUSES = {"ACTIVE", "COMPLETED", "CANCELLED"}
FORMATS = {"markdown", "text", "json"}
REQUIRED_FIELDS = ["schema_version", "batch_id", "title", "task_type", "status",
                   "public_path", "worker_prompt", "evidence_manifest",
                   "output_expectations"]
SELF_ID_MARKER = "identify yourself"

CAND_SECTION = re.compile(r"^=== CANDIDATE: (\S+) \(module (\d+) - ([^)]+)\) ===",
                          re.M)
CAND_LINE = re.compile(
    r"^- (0x[0-9a-fA-F]+): size (\d+), callers (\S+), callees (\S+), "
    r"extent (\S+)[^,]*, fixups (\S+), cross_build_match (\S+) \(([^)]*)\)"
    r"(?: (OCCUPIED by PROVEN (\S+)))?", re.M)


class Report:
    def __init__(self):
        self.fails, self.warns, self.infos = [], [], []

    def fail(self, check, msg):
        self.fails.append((check, msg))

    def warn(self, check, msg):
        self.warns.append((check, msg))

    def info(self, check, msg):
        self.infos.append((check, msg))

    def dump(self):
        for label, rows in (("FAIL", self.fails), ("WARN", self.warns),
                            ("INFO", self.infos)):
            for check, msg in rows:
                print(f"{label:4} [{check}] {msg}")
        print(f"\n{len(self.fails)} failure(s), {len(self.warns)} warning(s), "
              f"{len(self.infos)} info note(s)")


def load_map(path):
    out = {}
    for ln in path.read_text(errors="replace").splitlines():
        m = re.match(r"\s*0001:([0-9a-fA-F]{8})\s+(\S+)", ln)
        if m:
            out[int(m.group(1), 16)] = m.group(2)
    return out


def diff_runs(a, b):
    runs, i = [], 0
    while i < len(a):
        if a[i] != b[i]:
            j = i
            while j < len(a) and a[j] != b[j]:
                j += 1
            runs.append((i, j - i))
            i = j
        else:
            i += 1
    return runs


# The generator discloses, per candidate section, what the public helper
# corpus already calls each address. A disclosed conflict is the "name under
# challenge" case this checker's header describes: the worker is shown the
# contradiction up front, and the label carries no naming authority.
# Keep this rule in lockstep with tools/agent_workbench/public_gate.py on the
# private side (the two implementations have drifted before).
DISCLOSURE = "helper label at this address:"


def parse_candidates(prompt):
    """-> {symbol: [{addr, size, extent, xb_off, xb_kind, occupied_by,
    disclosed}]}"""
    out = {}
    sections = list(CAND_SECTION.finditer(prompt))
    for k, sec in enumerate(sections):
        body = prompt[sec.end(): sections[k + 1].start() if k + 1 < len(sections)
                      else len(prompt)]
        rows = []
        disclosed = DISCLOSURE in body
        for m in CAND_LINE.finditer(body):
            xb = m.group(7)
            rows.append({
                "addr": int(m.group(1), 16),
                "size": int(m.group(2)),
                "extent": None if m.group(5) in ("None", "INVALID") else int(m.group(5)),
                "xb_off": None if xb in ("none", "None", "") else int(xb, 16),
                "xb_kind": m.group(8).strip(),
                "occupied_by": m.group(10),
                "disclosed": disclosed,
            })
        out[sec.group(1)] = rows
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=".", help="repository root")
    ap.add_argument("--strict", action="store_true", help="warnings also fail")
    args = ap.parse_args()
    root = Path(args.repo).resolve()
    wb = root / "agent_workbench"
    rep = Report()

    v11_bytes = (root / "symbols/gw-genewars-1_1-nov_1996.bytes").read_bytes()
    b2_bytes = (root / "symbols/gw-genewars-beta2-jul_1996.bytes").read_bytes()
    v11_map = load_map(root / "symbols/gw-genewars-1_1-nov_1996.map")
    v11_map_by_name = {}
    for a, n in v11_map.items():
        v11_map_by_name.setdefault(n, a)
    xml = (root / "symbols/gw-genewars-1_1-nov_1996.xml").read_text(errors="replace")

    def xml_function_at(addr):
        m = re.search(r'<FUNCTION ENTRY_POINT="0x0*%X" NAME="([^"]*)"' % addr, xml, re.I)
        if not m:
            return None
        seg = xml[m.start():m.start() + 1500]
        rng = re.search(r'ADDRESS_RANGE START="(0x[0-9a-fA-F]+)" END="(0x[0-9a-fA-F]+)"', seg)
        size = (int(rng.group(2), 16) - int(rng.group(1), 16) + 1) if rng else None
        return {"name": m.group(1), "size": size}

    if not (wb / "protocol/corpus_notes.md").exists():
        rep.fail("evidence", "protocol/corpus_notes.md missing but referenced by "
                             "batch evidence notes")
    if not (root / ".gitattributes").exists():
        rep.warn("schema", ".gitattributes missing - text corpus files mutate on "
                           "CRLF checkouts and byte-size claims drift")

    batch_dirs = sorted(p for p in (wb / "batches").iterdir() if p.is_dir())
    batches = {}
    for bdir in batch_dirs:
        bid = bdir.name
        bj_path = bdir / "batch.json"
        if not bj_path.exists():
            rep.fail("schema", f"{bid}: batch.json missing")
            continue
        bj = json.loads(bj_path.read_text(encoding="utf-8"))
        batches[bid] = bj

        for f in REQUIRED_FIELDS:
            if f not in bj:
                rep.fail("schema", f"{bid}: missing field '{f}'")
        if bj.get("batch_id") != bid:
            rep.fail("schema", f"{bid}: batch_id says {bj.get('batch_id')}")
        if bj.get("status") not in STATUSES:
            rep.fail("schema", f"{bid}: bad status {bj.get('status')!r}")
        if bj.get("output_expectations", {}).get("format") not in FORMATS:
            rep.fail("schema", f"{bid}: bad output_expectations.format")
        if bj.get("public_path", "").rstrip("/") != f"agent_workbench/batches/{bid}":
            rep.fail("schema", f"{bid}: public_path {bj.get('public_path')!r} does "
                               f"not match folder")

        pt_path = bdir / "prompt.txt"
        if not pt_path.exists():
            rep.fail("schema", f"{bid}: prompt.txt missing")
        else:
            pt = pt_path.read_text(encoding="utf-8")
            wp = bj.get("worker_prompt", "")
            if pt != wp:
                if pt.replace("\r\n", "\n") == wp.replace("\r\n", "\n"):
                    rep.info("schema", f"{bid}: prompt.txt matches worker_prompt "
                                       f"after newline normalization (checkout eol)")
                else:
                    rep.fail("schema", f"{bid}: prompt.txt != worker_prompt")

        wp = bj.get("worker_prompt", "")
        if not wp.startswith("WORKER BRIEFING"):
            rep.fail("briefing", f"{bid}: worker_prompt does not start with the "
                                 f"mandatory briefing")
        if SELF_ID_MARKER not in wp:
            rep.warn("briefing", f"{bid}: briefing lacks the self-identification "
                                 f"bullet (pre-protocol legacy batch?)")

        for ev in bj.get("evidence_manifest", []):
            ref = ev.get("ref", "")
            rel = ref.split(":", 1)[1] if ":" in ref else ref
            if not (root / rel).exists():
                rep.fail("evidence", f"{bid}: evidence ref not in repo: {ref}")

        listed = set(bj.get("returns", []))
        rdir = bdir / "returns"
        on_disk = {p.name for p in rdir.iterdir()} if rdir.exists() else set()
        for r in listed - on_disk:
            rep.fail("returns", f"{bid}: listed return missing on disk: {r}")
        for r in on_disk - listed:
            rep.warn("returns", f"{bid}: file in returns/ not listed in batch.json: {r}")

    # CURRENT.md list + statuses
    current = (wb / "CURRENT.md").read_text(encoding="utf-8", errors="replace")
    listed = {}
    for m in re.finditer(r"^- `(bw-[0-9a-f]{12})`(?:\s*[-–]\s*(\w+))?", current, re.M):
        listed[m.group(1)] = m.group(2)
    for bid in batches:
        if bid not in listed:
            rep.fail("current", f"{bid}: published batch not listed in CURRENT.md")
        else:
            st = listed[bid]
            if st is None:
                rep.warn("current", f"{bid}: CURRENT.md entry carries no status marker")
            elif st != batches[bid].get("status"):
                rep.fail("current", f"{bid}: CURRENT.md says {st}, batch.json says "
                                    f"{batches[bid].get('status')}")
    for bid in listed:
        if bid not in batches:
            rep.fail("current", f"CURRENT.md lists non-existent batch {bid}")

    # candidate-level checks, and cross-batch collision registry
    claims = {}  # addr -> [(bid, symbol)]
    for bid, bj in batches.items():
        if bj.get("status") != "ACTIVE":
            continue
        wp = bj.get("worker_prompt", "")
        # Batches carrying the generator's "Address-space note" declare their
        # cross_build_match offsets in the original retail v1.0 flat image,
        # which is not published - those offsets cannot be byte-asserted here.
        # Legacy batches pointed workers at the published beta2 bytes, so the
        # assert stays in force for them.
        xb_public = "original_retail_v10" not in wp
        xb_noted = False
        cands = parse_candidates(wp)
        if not cands and bj.get("task_type", "").startswith("s11"):
            rep.warn("names", f"{bid}: no candidate sections parsed from an S11 prompt")
        for symbol, rows in cands.items():
            for r in rows:
                addr = r["addr"]
                claims.setdefault(addr, []).append((bid, symbol))

                pub_name = v11_map.get(addr)
                xf = xml_function_at(addr)
                exempt = r["occupied_by"] or r["disclosed"]
                if pub_name and pub_name != symbol and not exempt:
                    rep.fail("names", f"{bid}: {symbol} candidate 0x{addr:X} is "
                                      f"already `{pub_name}` in the public v1.1 map "
                                      f"with no disclosure line")
                elif xf and xf["name"] not in (symbol, pub_name) and not exempt:
                    rep.fail("names", f"{bid}: {symbol} candidate 0x{addr:X} is "
                                      f"already `{xf['name']}` in the public v1.1 XML "
                                      f"with no disclosure line")

                if r["occupied_by"]:
                    occ = r["occupied_by"]
                    occ_at = v11_map_by_name.get(occ)
                    if occ_at is None:
                        rep.info("occupied", f"{bid}: {symbol} 0x{addr:X} occupied by "
                                             f"{occ} - name absent from public map "
                                             f"(private-ledger claim, unverifiable here)")
                    elif occ_at != addr:
                        rep.fail("occupied", f"{bid}: {symbol} 0x{addr:X} claimed "
                                             f"occupied by {occ}, but public map has "
                                             f"{occ} at 0x{occ_at:X}"
                                             + (f" and 0x{addr:X} is `{v11_map[addr]}`"
                                                if addr in v11_map else ""))

                if r["extent"] is not None and xf and xf["size"] is not None \
                        and r["extent"] != xf["size"]:
                    rep.warn("extents", f"{bid}: {symbol} 0x{addr:X} extent "
                                        f"{r['extent']} vs XML size {xf['size']}")

                if r["xb_off"] is not None:
                    if not xb_public:
                        if not xb_noted:
                            rep.info("xbuild", f"{bid}: cross_build_match offsets "
                                               f"reference the unpublished v1.0 flat "
                                               f"image (original_retail_v10 note) - "
                                               f"skipped, not publicly verifiable")
                            xb_noted = True
                        continue
                    n = r["size"]
                    off_a = addr - V11_BASE
                    a = v11_bytes[off_a:off_a + n]
                    b = b2_bytes[r["xb_off"]:r["xb_off"] + n]
                    if len(a) < n or len(b) < n:
                        rep.fail("xbuild", f"{bid}: {symbol} 0x{addr:X}: window out of "
                                           f"range (v1.1 or beta2)")
                        continue
                    runs = diff_runs(a, b)
                    kind = r["xb_kind"]
                    if kind == "exact_byte_match":
                        if runs:
                            rep.fail("xbuild", f"{bid}: {symbol} 0x{addr:X} claims "
                                               f"exact_byte_match at beta2 "
                                               f"0x{r['xb_off']:X} but {len(runs)} diff "
                                               f"run(s) ({sum(l for _, l in runs)}/{n} "
                                               f"bytes differ)")
                    else:  # relocation-tolerant kinds
                        bad = [x for x in runs if x[1] > 4]
                        if bad or sum(l for _, l in runs) > max(4, n // 3):
                            rep.fail("xbuild", f"{bid}: {symbol} 0x{addr:X} claims "
                                               f"{kind} at beta2 0x{r['xb_off']:X} but "
                                               f"diffs are not relocation-shaped "
                                               f"({len(runs)} runs, "
                                               f"{sum(l for _, l in runs)}/{n} bytes)")

    # Component-aware injectivity: a GLOBAL_UNSAT component is deliberately
    # kept in ONE card and its members legitimately share candidate addresses,
    # so a collision is allowed iff every colliding pair sits in a single batch
    # whose research_contract declares all of those symbols as component
    # members. Cross-batch collisions, and undeclared same-batch collisions,
    # remain failures. Lockstep with private public_gate.py (see above).
    for addr, who in claims.items():
        syms = {s for _, s in who}
        if len(syms) <= 1:
            continue
        bids = {b for b, _ in who}
        if len(bids) == 1:
            rc = batches[next(iter(bids))].get("research_contract") or {}
            members = rc.get("component_members")
            if isinstance(members, list) and syms <= set(members):
                continue
        rep.fail("collide", f"0x{addr:X} offered to multiple symbols across "
                            f"ACTIVE batches: "
                            + ", ".join(f"{s} ({b})" for b, s in who))

    rep.dump()
    return 1 if rep.fails or (args.strict and rep.warns) else 0


if __name__ == "__main__":
    sys.exit(main())
