# Signal Sprint — current 1a349 GDK post-Identity package preflight

## Immutable lineage

This contract applies only to the current frozen GDK lineage:

- Factory repository: shihuiarenjinba-png/AI-Game-Factory
- Factory branch: codex/signal-sprint-frozen-source-ref-20261124
- Frozen source SHA: 1a349faa41663c417c40710140a4d50c79b62b78
- Request ID: game-signal-sprint-1a349faa41663c417c40710140a4d50c79b62b78
- PR30 protected source SHA: a377043d3c9ab0c71d9a100cdb841dd7000313b9
- User-provided Identity fingerprint: 3c5a100f6d9f123e43b18b060e017d2fae3cbabd2d0c9ef55fa9492a8919b3a0
- Identity return target: products/signal-sprint/store/approved-identity.json

The historical c058 lineage is not a fallback. The already supplied GDK Identity reference is reused; this workflow does not request it again.

## Contract

The new read-only validator is gdk_current_lineage_post_identity_preflight.py. It checks:

1. Identity preview receipt SHA, exact request/source/branch tuple, user-provided Identity identifiers and fingerprint, completed build run, EXE SHA, attestation/artifact bindings, and explicit false GUI/package acceptance flags.
2. Exact approved-identity.json bytes, including current source/request, the supplied Identity fields and the measured EXE SHA. Version is prohibited inside this Identity file.
3. A separate CAS receipt bound to the Factory repository/branch/path, expected source head, one-file change list, direct parent source SHA, measured Identity file SHA and Identity fingerprint. The commit_verified flag may only be produced after an independent GitHub commit/blob check; this validator does not perform CAS or the GitHub check.
4. A separately reviewed four-part A.B.C.0 GDK package Version.
5. An approved four-file PNG manifest, bound to Identity SHA and Version, plus actual asset SHA-256 and dimensions:
   - StoreLogo.png: 100×100
   - Logo.png: 150×150
   - SmallLogo.png: 44×44
   - SplashScreen.png: 1920×1080
6. A Windows GDK SDK capability receipt bound to the same build run and workflow HEAD, with an existing SDK root, approved SDK version, MakePkg and SubmissionValidator SHA-256 values, and Microsoft signer evidence.
7. A GDK_GAME / MSIXVC2 artifact receipt whose declared size and SHA-256 match the downloaded artifact bytes. An ordinary MSIX receipt is rejected. Signing remains a separate gate.
8. A separate WIN/LOSE revision gate and a separate physical GDK GUI / JA-EN UIA / LOST / human-QA gate. A cloud CI PASS never becomes a GUI PASS.

Missing prerequisites produce explicit HOLD codes and an artifact-producing result. Invalid or cross-lineage evidence produces CONFLICT. No real CAS, MakePkg execution, signing, MSIXVC2 build, Store submission, or source mutation is performed.
The Windows and Ubuntu pull-request jobs execute this current-state check and upload one JSON preflight receipt per OS. A successful CI job means the HOLD contract behaved correctly; it is not a GUI or package PASS.

## Current evidence snapshot — 2026-12-02

The refreshed identity-only preview is bound to:

- Factory workflow HEAD: 2429737b53885e244c935433018f9e3402f268dc
- Completed Windows build run: 46724918175
- EXE Artifact: 15529832353
- EXE SHA-256: 496b551bb4214f54c7ecb791c01659c3b7673d083a98b834b660164e288a8e37
- Completed-build attestation Artifact: 15530061034
- Build-proof Artifact: 15529537930
- GDK readiness Artifact: 15527627462
- Read-only SDK capability Artifact: 15527712213
- Cloud revision preflight Artifact: 15528966594

The preview remains dry-run only, request_submitted=false, cas_status=NOT_APPLIED, with zero GitHub API/write calls. The actual preflight result is HOLD_POST_IDENTITY_PACKAGE_PREREQUISITES.

Current explicit HOLDs:

- HOLD_APPROVED_IDENTITY_FILE_NOT_RETURNED — the user-provided reference exists, but the approved file has not been returned by CAS.
- HOLD_CAS_RETURN_RECEIPT_NOT_PRESENT.
- HOLD_EXPLICIT_GDK_VERSION_APPROVAL_MISSING.
- HOLD_APPROVED_GDK_ASSET_MANIFEST_MISSING.
- HOLD_GDK_SDK_ROOT_NOT_FOUND.
- HOLD_GDK_MSIXVC2_ARTIFACT_NOT_BUILT.
- HOLD_REQUIRED_WIN_LOSE_REVISION_NOT_IN_FROZEN_SOURCE.
- HOLD_PHYSICAL_GDK_GUI_RECEIPT_MISSING.

The first missing condition is the approved Identity return. No package or product acceptance is claimed.

## Run

    python gdk_current_lineage_post_identity_preflight.py --identity-preview evidence/signal-sprint-gdk-identity-return-preview.json --sdk-capability evidence/gdk-sdk-capability.json --revision-preflight evidence/cloud-revision-preflight.json --output evidence/signal-sprint-current-gdk-post-identity-preflight.json

As actual reviewed inputs become available, supply the approved Identity, CAS receipt, Version approval, asset manifest and files, SDK receipt, MSIXVC2 receipt and downloaded artifact, signing receipt, and physical GUI receipt. Missing inputs remain HOLD; they do not auto-stop the cloud check.

## Trust boundary and safety

The preview and manifest self-hashes are consistency checks, not digital signatures. In this run, upstream Build Attestation and downloaded artifact SHA values were independently checked against GitHub artifact metadata and actual EXE bytes. Future CAS receipts must only be issued after independent GitHub commit/blob verification.

- GDK_GAME only; ordinary_msix_allowed=false.
- No guessed Identity, Version, assets, SDK or package values.
- No re-request of the already supplied Identity reference.
- No CAS, MakePkg, signing, MSIXVC2 build or Store submission from this preflight.
- No GUI PASS inferred from CI.
- No edit to frozen source SHA, PR30 source SHA, or central ledger 36.

Positive tests use synthetic fixture bytes only; they are contract tests, not real package, signing or physical GUI evidence.
