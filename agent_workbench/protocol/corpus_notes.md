# Workbench corpus notes

Address conventions for the public corpus files in `symbols/`. Batch
evidence manifests refer to this document ("the workbench corpus notes").
The named check values let anyone re-verify each rule in seconds.

## v1.1 (November 1996 release)

| artifact | address space |
|---|---|
| `gw-genewars-1_1-nov_1996.map` (`0001:` values) | corpus flat addresses |
| `gw-genewars-1_1-nov_1996.xml` (entry points / ranges) | corpus flat addresses |
| `gw-genewars-1_1-nov_1996.bytes` | file offset = corpus address - 0x10000 |

- The map, XML, and bytes share ONE address space: the map's `0001:`
  segment values. Check: `IsSamplePlaying_` map 0x96180 -> file 0x86180
  decodes as a function prologue.
- XML `ADDRESS_RANGE` END is **inclusive** of the last instruction byte.
  Function size is `END - START + 1`, not `END - START`.
- The v1.1 map and XML are **recovered** artifacts produced by this
  project, not original build output. Their labels have no independent
  naming authority; they agree with each other and, where checked, with
  the symboled beta2 build.
- The `.bytes` snapshot is unrelocated: bytes inside fixup sites can
  differ from a relocated in-memory image.

## beta2 (July 1996 debug build)

| artifact | address space |
|---|---|
| `gw-genewars-beta2-jul_1996-original_bld.map` | **file offsets into `.bytes`, directly** |
| `gw-genewars-beta2-jul_1996.map` | original values **+ 0x10000** (NOT file offsets) |
| `gw-genewars-beta2-jul_1996.xml` | file-offset space (same as original_bld) |
| `gw-genewars-beta2-jul_1996.bytes` | - |

- **The trap:** the repo ships two beta2 maps exactly 0x10000 apart. "File
  offset = map value directly" is true only for `original_bld.map`. Using
  the derived `beta2-jul_1996.map` value directly lands 0x10000 deep into
  the wrong bytes. Check: `matherr_` original_bld 0xDEAC8 -> bytes
  `31 c0 c3` (`xor eax,eax; ret`, the Watcom default); the derived map's
  0xEEAC8 read directly lands in ASCII string data.
- beta2 is an original symboled build, so its names are ground truth for
  cross-build work; its XML extents, however, are raw/uncurated (many
  over-extended ranges) - do not carry the v1.1 END convention onto beta2
  or vice versa.

## Cross-build offsets in batch data

`cross_build_match` values in candidate sections are match offsets in the
address space each batch names in its per-candidate "Address-space note".
Batches published before that note existed (2026-09-02) emitted offsets in
the original retail v1.0 flat image space - a space with NO published flat
image (only the LE-packed v1.0 executable is public) - so those offsets
cannot be verified from public data. Workers: never resolve cross-build
offsets against `gw-genewars-beta2-jul_1996.bytes` unless the batch
explicitly names beta2 as the space, and never silently rebase them; if an
offset does not match the bytes you observe, report that as an OBSERVATION
with the exact offsets you checked.
