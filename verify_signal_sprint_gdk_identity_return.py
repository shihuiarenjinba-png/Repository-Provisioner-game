"""Run the read-only GitHub verifier for the current Signal Sprint GDK return.

Requires GitHub CLI authentication with contents:read on AI-Game-Factory.
No write scope is used or required.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from package_identity_provisioner import (
    Job,
    ProductConfig,
    validate_gdk_identity_return_preview_receipt,
)
from gdk_identity_return_readonly import (
    BRANCH,
    REPOSITORY,
    REQUEST,
    SOURCE,
    ReadOnlyGdkIdentityReturnVerifier,
)


def load_preview(path: Path) -> dict:
    if path.is_symlink() or not path.is_file():
        raise ValueError("IDENTITY_PREVIEW_FILE_MISSING_OR_LINKED")
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict) or not validate_gdk_identity_return_preview_receipt(raw):
        raise ValueError("IDENTITY_PREVIEW_INVALID")
    return raw


def run(preview_path: Path) -> dict:
    preview = load_preview(preview_path)
    config = ProductConfig.load(Path(__file__).resolve().parent / "config.json")
    identity_ref = preview["identity_reference"]
    identifiers = identity_ref["identifiers"]
    official = {
        "request_id": REQUEST,
        "product_type": "GAME",
        "slug": "signal-sprint",
        "source_sha": SOURCE,
        "identity_source": identity_ref["type"],
        "provided_at": identity_ref["provided_at"],
        **identifiers,
        "packaging_family": preview["registration_family"],
    }
    job = Job.validate({
        "schema_version": "1.0",
        "request_id": REQUEST,
        "product_type": "GAME",
        "source_factory": "AI-Game-Factory",
        "source_repository": REPOSITORY,
        "source_branch": BRANCH,
        "source_sha": SOURCE,
        "slug": "signal-sprint",
        "display_name": "Signal Sprint - Offline Route Puzzle",
        "target_owner": config.target_owner,
        "dry_run": True,
        "requested_actions": [
            "BUILD_WINDOWS",
            "INSPECT_PACKAGE",
            "LOOKUP_OFFICIAL_IDENTITY",
            "PROPOSE_GITHUB_RETURN",
        ],
    }, config)
    build = preview["build_provenance"]
    package = {
        "sha256": build["exe_sha256"],
        "signature_status": "NOTSIGNED",
    }
    receipt = ReadOnlyGdkIdentityReturnVerifier().verify(
        job,
        config,
        official,
        package,
        identity_ref["fingerprint_sha256"],
    )
    receipt["preview_receipt_sha256"] = preview["receipt_sha256"]
    receipt["factory_build_run_id"] = build["run_id"]
    receipt["factory_workflow_head_sha"] = build["workflow_head_sha"]
    receipt["factory_exe_sha256"] = build["exe_sha256"]
    receipt["factory_exe_artifact_id"] = build["exe_artifact_id"]
    return receipt


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--identity-preview",
        type=Path,
        default=Path("evidence/signal-sprint-gdk-identity-return-preview.json"),
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("signal-sprint-gdk-identity-return-readonly.json"),
    )
    args = parser.parse_args()
    receipt = run(args.identity_preview)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(receipt, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(receipt["status"])
    print(receipt.get("failure_reason") or receipt.get("identity_commit_sha") or
          receipt.get("observed_branch_head_sha") or "")
    return 2 if receipt["outcome"] == "CONFLICT" else 0


if __name__ == "__main__":
    raise SystemExit(main())
