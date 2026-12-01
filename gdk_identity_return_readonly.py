"""Read-only verification of the current Signal Sprint GDK Identity return on GitHub.

This module never performs a CAS or any GitHub write. It distinguishes an
observed add-only return from a matching file that already exists on a later
branch head, and from conflicting remote state.
"""
from __future__ import annotations

import base64
import hashlib
import json
import re
import urllib.error
import urllib.request
from typing import Any, Callable
from urllib.parse import quote, urlencode

from package_identity_provisioner import (
    ConflictError,
    GitHubReturnClient,
    HoldError,
    Job,
    PINNED_SIGNAL_SPRINT_GDK_IDENTITY,
    PINNED_SIGNAL_SPRINT_GDK_IDENTITY_PROVIDED_AT,
    ProductConfig,
    RetryableError,
    GDK_USER_IDENTITY_SOURCE,
    canonical_hash,
    signal_sprint_gdk_lineage,
)

SOURCE = "1a349faa41663c417c40710140a4d50c79b62b78"
REQUEST = "game-signal-sprint-" + SOURCE
BRANCH = "codex/signal-sprint-frozen-source-ref-20261124"
REPOSITORY = "shihuiarenjinba-png/AI-Game-Factory"
IDENTITY_PATH = "products/signal-sprint/store/approved-identity.json"
IDENTITY_COMMIT_MESSAGE = "store: return verified Partner Center identity for signal-sprint"
HEX40 = re.compile(r"^[a-f0-9]{40}$")
HEX64 = re.compile(r"^[a-f0-9]{64}$")


def git_blob_sha(raw: bytes) -> str:
    """Return the Git SHA-1 blob object ID for exact file bytes."""
    header = b"blob " + str(len(raw)).encode("ascii") + b"\0"
    return hashlib.sha1(header + raw).hexdigest()


def github_get(endpoint: str, body: dict[str, Any] | None = None,
               allow_missing: bool = False) -> Any:
    """Unauthenticated GET against the public Factory repository; never writes."""
    if body is not None or endpoint == "graphql":
        raise ConflictError("READONLY_RETURN_WRITE_ENDPOINT_FORBIDDEN")
    if not isinstance(endpoint, str) or not endpoint.startswith("repos/"):
        raise ConflictError("READONLY_RETURN_ENDPOINT_NOT_ALLOWLISTED")
    request = urllib.request.Request(
        "https://api.github.com/" + endpoint,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "SignalSprint-GDK-ReadOnly-Verifier",
            "X-GitHub-Api-Version": "2022-11-28",
        },
        method="GET",
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            raw = response.read(8 * 1024 * 1024 + 1)
    except urllib.error.HTTPError as exc:
        detail = exc.read(4096).decode("utf-8", errors="replace")
        if allow_missing and exc.code == 404:
            return None
        if (exc.code == 429 or exc.code >= 500
                or (exc.code == 403 and (
                    "rate limit" in detail.lower()
                    or exc.headers.get("X-RateLimit-Remaining") == "0"
                ))):
            raise RetryableError("GitHub read API temporarily unavailable") from exc
        if exc.code in {401, 403}:
            raise HoldError("GitHub read access is insufficient") from exc
        if exc.code == 404:
            raise ConflictError("GitHub branch or commit was not found") from exc
        raise HoldError("GitHub read API failed (HTTP " + str(exc.code) + ")") from exc
    except (urllib.error.URLError, TimeoutError) as exc:
        raise RetryableError("GitHub read API transport failed") from exc
    if len(raw) > 8 * 1024 * 1024:
        raise HoldError("GitHub read response exceeded size limit")
    try:
        return json.loads(raw.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise RetryableError("GitHub read API returned invalid JSON") from exc


def _unique_json_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("DUPLICATE_JSON_KEY")
        result[key] = value
    return result


def expected_approved_identity_bytes(
    job: Job, official: dict[str, Any], package: dict[str, Any]
) -> bytes:
    """Reproduce the exact add-only approved-identity.json bytes used by CAS."""
    if (not isinstance(job, Job) or not job.dry_run
            or signal_sprint_gdk_lineage(job) != "CURRENT_1A349"
            or job.request_id != REQUEST or job.source_sha != SOURCE
            or job.source_branch != BRANCH or job.source_repository != REPOSITORY
            or job.slug != "signal-sprint" or job.product_type != "GAME"):
        raise ConflictError("READONLY_RETURN_JOB_NOT_CURRENT_1A349")
    expected_official = {
        "request_id": REQUEST,
        "product_type": "GAME",
        "slug": "signal-sprint",
        "source_sha": SOURCE,
        "identity_source": GDK_USER_IDENTITY_SOURCE,
        "provided_at": PINNED_SIGNAL_SPRINT_GDK_IDENTITY_PROVIDED_AT,
        **PINNED_SIGNAL_SPRINT_GDK_IDENTITY,
        "packaging_family": "GDK",
    }
    if not isinstance(official, dict) or set(official) != set(expected_official):
        raise ConflictError("READONLY_RETURN_IDENTITY_SCHEMA_MISMATCH")
    if any(type(official.get(key)) is not type(value) or official.get(key) != value
           for key, value in expected_official.items()):
        raise ConflictError("READONLY_RETURN_IDENTITY_FINGERPRINT_MISMATCH")
    if (not isinstance(package, dict)
            or not HEX64.fullmatch(str(package.get("sha256", "")))
            or package.get("signature_status") != "NOTSIGNED"):
        raise ConflictError("READONLY_RETURN_PACKAGE_BINDING_INVALID")

    common = {
        "schema_version": "1.0",
        "reviewed": True,
        "request_id": job.request_id,
        "product_type": job.product_type,
        "slug": job.slug,
        "source_factory": job.source_factory,
        "source_repository": job.source_repository,
        "source_branch": job.source_branch,
        "source_sha": job.source_sha,
        "verified_source_sha": job.source_sha,
        "package_sha256": package["sha256"],
        "package_family_name": official["package_family_name"],
        "package_sid": official["package_sid"],
        "signature_status": package["signature_status"],
        "store_id": official["store_id"],
        "name": official["name"],
        "publisher": official["publisher"],
    }
    approved = {
        **common,
        "source": "partner_center_user_provided",
        "identity_source": GDK_USER_IDENTITY_SOURCE,
        "provided_at": official["provided_at"],
        "packaging_family": "GDK",
        "publisher_display_name": official["publisher_display_name"],
        "xbox_title_id": official["xbox_title_id"],
        "xbox_scid": official["xbox_scid"],
        "msa_app_id": official["msa_app_id"],
    }
    return (json.dumps(approved, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


class ReadOnlyGdkIdentityReturnVerifier:
    """Read GitHub ref, Contents, path history, commit and tree; never write."""

    def __init__(self, api: Callable[..., Any] | None = None):
        self.api = api or github_get

    @staticmethod
    def _base_receipt(
        job: Job, identity_fingerprint: str, expected_bytes: bytes, calls: list[str]
    ) -> dict[str, Any]:
        return {
            "schema": "signal-sprint-current-gdk-identity-return-readonly-v1",
            "status": "HOLD_NOT_CHECKED",
            "outcome": "HOLD",
            "verification_mode": "READ_ONLY_GITHUB_GET",
            "read_only": True,
            "repository": REPOSITORY,
            "branch": BRANCH,
            "path": IDENTITY_PATH,
            "request_id": job.request_id,
            "source_sha": job.source_sha,
            "expected_parent_sha": SOURCE,
            "identity_reference_fingerprint_sha256": identity_fingerprint,
            "expected_file_sha256": hashlib.sha256(expected_bytes).hexdigest(),
            "expected_file_git_blob_sha": git_blob_sha(expected_bytes),
            "expected_file_size_bytes": len(expected_bytes),
            "observed_branch_head_sha": None,
            "identity_file_exists": False,
            "identity_file_git_blob_sha": None,
            "computed_identity_file_git_blob_sha": None,
            "identity_file_sha256": None,
            "identity_file_size_bytes": None,
            "identity_file_bytes_match": False,
            "identity_path_commit_history_count": None,
            "identity_path_latest_commit_sha": None,
            "identity_commit_sha": None,
            "identity_commit_parent_shas": [],
            "identity_commit_tree_sha": None,
            "tree_blob_sha": None,
            "github_read_calls": calls,
            "github_write_calls": 0,
            "cas_write_performed": False,
            "central_ledger_modified": False,
            "ordinary_msix_allowed": False,
            "msix_status": "NOT_BUILT",
            "physical_gui_verified": False,
            "gdk_package_verified": False,
            "product_acceptance": False,
            "failure_reason": None,
        }

    def verify(
        self,
        job: Job,
        config: ProductConfig,
        official: dict[str, Any],
        package: dict[str, Any],
        expected_identity_fingerprint_sha256: str,
    ) -> dict[str, Any]:
        calls: list[str] = []
        identity_fingerprint = (
            canonical_hash(official) if isinstance(official, dict) else ""
        )
        try:
            expected_bytes = expected_approved_identity_bytes(job, official, package)
            if (not isinstance(expected_identity_fingerprint_sha256, str)
                    or not HEX64.fullmatch(expected_identity_fingerprint_sha256)
                    or identity_fingerprint != expected_identity_fingerprint_sha256):
                raise ConflictError("READONLY_RETURN_EXPECTED_IDENTITY_FINGERPRINT_MISMATCH")
            if (config.product_type != "GAME"
                    or config.source_repository != REPOSITORY
                    or config.source_factory != "AI-Game-Factory"):
                raise ConflictError("READONLY_RETURN_CONFIG_NOT_ALLOWLISTED")

            receipt = self._base_receipt(
                job, identity_fingerprint, expected_bytes, calls
            )
            base = f"repos/{REPOSITORY}/"

            def read(endpoint: str, body: dict[str, Any] | None = None,
                     allow_missing: bool = False) -> Any:
                if body is not None or endpoint == "graphql":
                    raise ConflictError("READONLY_RETURN_WRITE_ENDPOINT_FORBIDDEN")
                calls.append(endpoint)
                value = self.api(endpoint, body=None, allow_missing=allow_missing)
                if (isinstance(value, dict) and value.get("encoding") == "base64"
                        and isinstance(value.get("content"), str)):
                    # GitHub Contents API may wrap base64 with line breaks.
                    value = dict(value)
                    value["content"] = "".join(value["content"].split())
                return value

            ref = read(base + "git/ref/heads/" + BRANCH)
            head_sha = ref.get("object", {}).get("sha") if isinstance(ref, dict) else None
            if not isinstance(head_sha, str) or not HEX40.fullmatch(head_sha):
                receipt.update(status="HOLD_BRANCH_HEAD_UNVERIFIED",
                               outcome="HOLD", failure_reason="BRANCH_HEAD_INVALID_OR_MISSING")
                return receipt
            receipt["observed_branch_head_sha"] = head_sha

            # Validate the live product manifest and proposal at the same branch ref.
            GitHubReturnClient(read)._verify_product(base, job, config)

            branch_ref = quote(BRANCH, safe="")
            file_endpoint = (
                base + "contents/" + IDENTITY_PATH + "?ref=" + branch_ref
            )
            existing = read(file_endpoint, allow_missing=True)
            query = urlencode({
                "path": IDENTITY_PATH,
                "sha": BRANCH,
                "per_page": 100,
            })
            history = read(base + "commits?" + query)
            if not isinstance(history, list):
                raise ConflictError("CONFLICT_APPROVED_IDENTITY_COMMIT_HISTORY_INVALID")
            receipt["identity_path_commit_history_count"] = len(history)
            receipt["identity_path_latest_commit_sha"] = (
                history[0].get("sha") if history and isinstance(history[0], dict) else None
            )
            if existing is None:
                if history:
                    receipt.update(
                        status="CONFLICT_APPROVED_IDENTITY_FILE_REMOVED_AFTER_RETURN",
                        outcome="CONFLICT",
                        failure_reason="PATH_HISTORY_SHOWS_RETURN_BUT_CURRENT_FILE_IS_ABSENT",
                    )
                elif head_sha == SOURCE:
                    receipt.update(
                        status="HOLD_APPROVED_IDENTITY_FILE_NOT_RETURNED",
                        outcome="NOT_RETURNED",
                        failure_reason="APPROVED_IDENTITY_FILE_ABSENT_AT_FROZEN_SOURCE_HEAD",
                    )
                else:
                    receipt.update(
                        status="CONFLICT_BRANCH_DRIFT_WITHOUT_IDENTITY",
                        outcome="CONFLICT",
                        failure_reason="BRANCH_ADVANCED_BUT_APPROVED_IDENTITY_FILE_IS_ABSENT",
                    )
                return receipt

            if (not isinstance(existing, dict) or existing.get("type") != "file"
                    or existing.get("path") != IDENTITY_PATH
                    or existing.get("encoding") != "base64"):
                raise ConflictError("CONFLICT_APPROVED_IDENTITY_CONTENTS_METADATA")
            encoded = existing.get("content")
            if not isinstance(encoded, str):
                raise ConflictError("CONFLICT_APPROVED_IDENTITY_CONTENTS_MISSING")
            try:
                raw = base64.b64decode("".join(encoded.split()), validate=True)
            except (ValueError, TypeError) as exc:
                raise ConflictError("CONFLICT_APPROVED_IDENTITY_BASE64_INVALID") from exc

            observed_blob_sha = existing.get("sha")
            computed_blob_sha = git_blob_sha(raw)
            receipt.update(
                identity_file_exists=True,
                identity_file_git_blob_sha=observed_blob_sha,
                computed_identity_file_git_blob_sha=computed_blob_sha,
                identity_file_sha256=hashlib.sha256(raw).hexdigest(),
                identity_file_size_bytes=len(raw),
                identity_file_bytes_match=(raw == expected_bytes),
            )
            if (type(existing.get("size")) is not int
                    or existing["size"] != len(raw)
                    or observed_blob_sha != computed_blob_sha):
                raise ConflictError("CONFLICT_APPROVED_IDENTITY_GIT_BLOB_OR_SIZE_MISMATCH")
            if raw != expected_bytes:
                try:
                    json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_unique_json_object)
                except (UnicodeError, ValueError) as exc:
                    raise ConflictError("CONFLICT_APPROVED_IDENTITY_JSON_INVALID") from exc
                raise ConflictError("CONFLICT_APPROVED_IDENTITY_BYTES_MISMATCH")

            if not history:
                raise ConflictError("CONFLICT_APPROVED_IDENTITY_COMMIT_HISTORY_MISSING")
            identity_commit_sha = history[0].get("sha") if isinstance(history[0], dict) else None
            if not isinstance(identity_commit_sha, str) or not HEX40.fullmatch(identity_commit_sha):
                raise ConflictError("CONFLICT_APPROVED_IDENTITY_COMMIT_SHA_INVALID")

            commit = read(base + "commits/" + identity_commit_sha)
            if not isinstance(commit, dict) or commit.get("sha") != identity_commit_sha:
                raise ConflictError("CONFLICT_APPROVED_IDENTITY_COMMIT_NOT_VERIFIED")
            parents = commit.get("parents")
            parent_shas = [
                parent.get("sha") for parent in parents
                if isinstance(parent, dict)
            ] if isinstance(parents, list) else []
            receipt["identity_commit_sha"] = identity_commit_sha
            receipt["identity_commit_parent_shas"] = parent_shas
            if parent_shas != [SOURCE]:
                raise ConflictError("CONFLICT_APPROVED_IDENTITY_PARENT_SHA_MISMATCH")

            commit_meta = commit.get("commit")
            tree_meta = commit_meta.get("tree") if isinstance(commit_meta, dict) else None
            tree_sha = tree_meta.get("sha") if isinstance(tree_meta, dict) else None
            message = commit_meta.get("message") if isinstance(commit_meta, dict) else None
            if not isinstance(tree_sha, str) or not HEX40.fullmatch(tree_sha):
                raise ConflictError("CONFLICT_APPROVED_IDENTITY_TREE_SHA_INVALID")
            if message != IDENTITY_COMMIT_MESSAGE:
                raise ConflictError("CONFLICT_APPROVED_IDENTITY_COMMIT_MESSAGE_MISMATCH")
            receipt["identity_commit_tree_sha"] = tree_sha

            tree = read(base + "git/trees/" + tree_sha + "?recursive=1")
            if not isinstance(tree, dict) or tree.get("truncated") is True:
                raise HoldError("HOLD_APPROVED_IDENTITY_TREE_NOT_FULLY_READ")
            entries = tree.get("tree")
            if not isinstance(entries, list):
                raise ConflictError("CONFLICT_APPROVED_IDENTITY_TREE_INVALID")
            matching = [entry for entry in entries
                        if isinstance(entry, dict) and entry.get("path") == IDENTITY_PATH]
            if len(matching) != 1:
                raise ConflictError("CONFLICT_APPROVED_IDENTITY_TREE_PATH_NOT_UNIQUE")
            entry = matching[0]
            tree_blob_sha = entry.get("sha")
            receipt["tree_blob_sha"] = tree_blob_sha
            if (entry.get("type") != "blob" or entry.get("mode") != "100644"
                    or tree_blob_sha != observed_blob_sha):
                raise ConflictError("CONFLICT_APPROVED_IDENTITY_TREE_BLOB_MISMATCH")
            if head_sha == SOURCE:
                raise ConflictError("CONFLICT_IDENTITY_FILE_PRESENT_AT_UNCHANGED_SOURCE_HEAD")
            if head_sha == identity_commit_sha:
                receipt.update(status="APPLIED", outcome="APPLIED")
            else:
                # The path-filtered history was queried with sha=<current branch>,
                # so this exact return commit is reachable from the observed HEAD.
                receipt.update(status="EXISTING_VERIFIED", outcome="EXISTING_VERIFIED")
            return receipt

        except ConflictError as exc:
            receipt = locals().get("receipt")
            if not isinstance(receipt, dict):
                receipt = self._base_receipt(
                    job, identity_fingerprint, locals().get("expected_bytes", b""), calls
                )
            receipt.update(
                status="CONFLICT",
                outcome="CONFLICT",
                failure_reason=str(exc),
            )
            return receipt
        except (HoldError, RetryableError) as exc:
            receipt = locals().get("receipt")
            if not isinstance(receipt, dict):
                receipt = self._base_receipt(
                    job, identity_fingerprint, locals().get("expected_bytes", b""), calls
                )
            receipt.update(
                status="HOLD_GITHUB_READ_UNAVAILABLE",
                outcome="HOLD",
                failure_reason=str(exc),
            )
            return receipt
        except Exception as exc:
            receipt = locals().get("receipt")
            if not isinstance(receipt, dict):
                receipt = self._base_receipt(
                    job, identity_fingerprint, locals().get("expected_bytes", b""), calls
                )
            receipt.update(
                status="HOLD_READONLY_VERIFIER_ERROR",
                outcome="HOLD",
                failure_reason=type(exc).__name__,
            )
            return receipt
