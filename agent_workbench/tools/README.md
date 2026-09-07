# Workbench tools

## validate_workbench.py

Fail-closed consistency checker for the published agent workbench. Run it
from the repository root before publishing or after editing anything under
`agent_workbench/`:

```
python agent_workbench/tools/validate_workbench.py            # exit 1 on failures
python agent_workbench/tools/validate_workbench.py --strict   # warnings fail too
```

Stdlib only, no dependencies. It asserts, per batch and across batches:
schema and status coherence, `prompt.txt` == `worker_prompt`, evidence refs
resolve, returns listed == returns on disk, CURRENT.md list and statuses
match `batch.json`, candidate addresses are not already differently-named
functions in the public v1.1 map/XML, "OCCUPIED by PROVEN" claims agree
with the public map, `cross_build_match` offsets actually hold against the
published beta2 bytes (exact kinds exact; relocation-tolerant kinds
dword-shaped), extents agree with the XML (END inclusive), and no address
is offered to two different symbols across ACTIVE batches. The cross-build
byte assertion applies only to batches whose prompts direct workers at the
published beta2 bytes; batches carrying the `original_retail_v10`
address-space note are skipped with an info note (those offsets reference
an unpublished v1.0 flat image and are not publicly verifiable).

Address conventions it relies on are documented in
[../protocol/corpus_notes.md](../protocol/corpus_notes.md).
