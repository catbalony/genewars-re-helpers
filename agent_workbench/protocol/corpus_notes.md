# Workbench corpus notes

Address conventions for the public corpus files in `symbols/`. Batch
evidence manifests refer to this document ("the workbench corpus notes").
Every rule below was verified against the published bytes on 2026-09-07;
the named check functions let anyone re-verify in seconds.

## v1.1 (November 1996 release)

| artifact | address space |
|---|---|
| `gw-genewars-1_1-nov_1996.map` (`0001:` values) | corpus flat addresses |
| `gw-genewars-1_1-nov_1996.xml` (entry points / ranges) | corpus flat addresses |
| `gw-genewars-1_1-nov_1996.bytes` | file offset = corpus address − 0x10000 |

- The map, XML, and bytes share ONE address space: the map's `0001:`
  segment values. Check: `IsSamplePlaying_` map 0x96180 → file 0x86180
  decodes as a function prologue.
- XML `ADDRESS_RANGE` END is **inclusive** of the last instruction byte
  (99.8% uniform; see batch `bw-c59498e516c3`'s return). Function size is
  `END − START + 1`, not `END − START`.
- The v1.1 map and XML are **recovered** artifacts produced by this
  project, not original build output. They agree with each other and,
  where checked, with the symboled beta2 build - but individual names are
  only as PROVEN as the project's ledgers say.

## beta2 (July 1996 debug build)

| artifact | address space |
|---|---|
| `gw-genewars-beta2-jul_1996-original_bld.map` | **file offsets into `.bytes`, directly** |
| `gw-genewars-beta2-jul_1996.map` | original values **+ 0x10000** (NOT file offsets) |
| `gw-genewars-beta2-jul_1996.xml` | file-offset space (same as original_bld) |
| `gw-genewars-beta2-jul_1996.bytes` | — |

- **The trap:** the repo ships two beta2 maps exactly 0x10000 apart. "File
  offset = map value directly" is true only for `original_bld.map`. Using
  the derived `beta2-jul_1996.map` value directly lands 0x10000 deep into
  the wrong bytes. Check: `matherr_` original_bld 0xDEAC8 → bytes
  `31 c0 c3` (`xor eax,eax; ret`, the Watcom default); the derived map's
  0xEEAC8 read directly lands in ASCII string data.
- beta2 is an original symboled build, so its names are ground truth for
  cross-build work; its XML extents, however, are raw/uncurated (many
  over-extended ranges) - do not carry the v1.1 END convention onto beta2
  or vice versa.

## Cross-build offsets in batch data

The `cross_build_match` values in the currently published batches
(`bw-1768bb2ef3d9`, `bw-8f09c30d7618`) were emitted in an address space
that is NOT the published `gw-genewars-beta2-jul_1996.bytes`. The private
generator has since identified that space as the original retail v1.0
flat image (a privately misnamed source file). No v1.0 flat image is
published - only the LE-packed `bin/gw-genewars-1_0-sep_1996.exe` - so
these offsets cannot be verified from public data. Workers: do not
resolve them against `gw-genewars-beta2-jul_1996.bytes`, and do not
silently rebase them; if an offset does not match the bytes you observe,
report that as an OBSERVATION with the exact offsets you checked. Future
batches label the address space explicitly in each candidate section
("Address-space note"). Publishers:
`agent_workbench/tools/validate_workbench.py` asserts offsets against the
published bytes where a batch's prompt names a published control image,
and skips (with an info note) offsets that reference unpublished spaces.
