# Source provenance

Last updated: 2026-10-28

Source: supplied `eng-research-specs-2026-10-28.zip`, SHA-256
`d3c4fd896790fbab3d627c507e5daa8c967680748c724f5975547cf51bf4d935`.
The original specification links the
[Notion research intent](https://app.notion.com/p/402a1ee8bd068049accae3dcf68095ae).
This implementation read the supplied ZIP, not the live Notion page or its
external bibliography. No claim of live external-source verification is made.

Eight schema files and seven positive/eight negative examples were copied
unchanged from `contracts/`. The original fixture strings and evidence labels
are synthetic examples. `fixtures/valid/expected-invalid.json` preserves the
original package's rejection index; its `invalid/` paths refer to the original
ZIP layout. The executable suite uses fixtures/invalid/ directly.

Four source documents are preserved under docs/specs/ with their original bytes:
FND-01, shared interfaces, research method and execution plan. Their historical
status and completion language remain source material. The current behavior is
owned by README.md and docs/semantics/README.md; executed evidence belongs to
reports/ and docs/results/2026/10-28/.

The next workstream was chosen as FND-01, the independent contract prerequisite
of the execution plan's recommended EN-03 energy slice. No energy controller,
provider runtime, cloud service, physical test, dataset purchase, or other
portfolio spec was implemented. The examples implement only public-contract
consumption in two different domains.

## Publication evidence

The [14 December comparison](docs/results/2026/12-14/publication.json) records the base revision, review scope and omissions. It establishes how the published source was selected. Scientific validation and historical replay require separate evidence.
