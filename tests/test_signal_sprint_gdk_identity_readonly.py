import base64
import hashlib
import json
import unittest
from urllib.parse import quote, urlencode

from package_identity_provisioner import Job, ProductConfig, canonical_hash
from gdk_identity_return_readonly import (
    BRANCH,
    IDENTITY_COMMIT_MESSAGE,
    IDENTITY_PATH,
    REPOSITORY,
    REQUEST,
    SOURCE,
    ReadOnlyGdkIdentityReturnVerifier,
    expected_approved_identity_bytes,
    git_blob_sha,
)

ROOT = __import__("pathlib").Path(__file__).resolve().parents[1]


def wrapped_base64(raw):
    encoded = base64.b64encode(raw).decode("ascii")
    return encoded[:20] + "\n" + encoded[20:]


def current_job(source_sha=SOURCE, request_id=REQUEST, source_branch=BRANCH):
    config = ProductConfig.load(ROOT / "config.json")
    return Job.validate({
        "schema_version": "1.0",
        "request_id": request_id,
        "product_type": "GAME",
        "source_factory": "AI-Game-Factory",
        "source_repository": REPOSITORY,
        "source_branch": source_branch,
        "source_sha": source_sha,
        "slug": "signal-sprint",
        "display_name": "Signal Sprint - Offline Route Puzzle",
        "target_owner": config.target_owner,
        "dry_run": True,
        "requested_actions": [
            "BUILD_WINDOWS", "INSPECT_PACKAGE",
            "LOOKUP_OFFICIAL_IDENTITY", "PROPOSE_GITHUB_RETURN",
        ],
    }, config)


def current_official():
    return {
        "request_id": REQUEST,
        "product_type": "GAME",
        "slug": "signal-sprint",
        "source_sha": SOURCE,
        "identity_source": "USER_PROVIDED_PARTNER_CENTER",
        "provided_at": "2026-10-28T10:49:00+09:00",
        "store_id": "9N21MJM7S57P",
        "name": "OkinawaDesktopTools.SignalSprint",
        "publisher": "CN=46263F21-A700-41DB-8C9B-114C22FB82FC",
        "publisher_display_name": "Okinawa Desktop Tools",
        "package_family_name": "OkinawaDesktopTools.SignalSprint_j8yefg9jgfh58",
        "package_sid": "S-1-15-2-1437967488-3265478925-1925977903-994526844-2895000717-1943620661-378024715",
        "packaging_family": "GDK",
        "xbox_title_id": "68721417",
        "xbox_scid": "00000000-0000-0000-0000-000068721417",
        "msa_app_id": "39852fc3-fa46-4bda-88aa-b35385488ced",
    }


class FakeGitHub:
    def __init__(self, head=None, file_state="valid", parent_sha=SOURCE,
                 head_after_return=None):
        self.job = current_job()
        self.config = ProductConfig.load(ROOT / "config.json")
        self.official = current_official()
        self.package = {"sha256": "e" * 64, "signature_status": "NOTSIGNED"}
        self.expected = expected_approved_identity_bytes(
            self.job, self.official, self.package
        )
        self.blob_sha = git_blob_sha(self.expected)
        self.commit_sha = "b" * 40
        self.tree_sha = "c" * 40
        self.head = head or self.commit_sha
        self.calls = []
        self.writes = []
        self.branch_ref = quote(BRANCH, safe="")
        self.file_endpoint = (
            f"repos/{REPOSITORY}/contents/{IDENTITY_PATH}?ref={self.branch_ref}"
        )
        self.history_endpoint = "repos/" + REPOSITORY + "/commits?" + urlencode({
            "path": IDENTITY_PATH, "sha": BRANCH, "per_page": 100,
        })
        self.tree_endpoint = (
            f"repos/{REPOSITORY}/git/trees/{self.tree_sha}?recursive=1"
        )
        self.commit = {
            "sha": self.commit_sha,
            "parents": [{"sha": parent_sha}],
            "commit": {
                "message": IDENTITY_COMMIT_MESSAGE,
                "tree": {"sha": self.tree_sha},
            },
        }
        self.history = [] if file_state == "missing" else [{"sha": self.commit_sha}]
        self.tree = {
            "truncated": False,
            "tree": [{
                "path": IDENTITY_PATH, "type": "blob", "mode": "100644",
                "sha": self.blob_sha,
            }],
        }
        if file_state == "missing":
            self.file = None
        else:
            raw = self.expected
            if file_state == "changed":
                raw = raw.replace(b"OkinawaDesktopTools.SignalSprint", b"Changed.SignalSprint")
            observed_blob = git_blob_sha(raw)
            if file_state == "bad_blob_sha":
                observed_blob = "f" * 40
            self.file = {
                "type": "file",
                "path": IDENTITY_PATH,
                "encoding": "base64",
                "content": wrapped_base64(raw),
                "size": len(raw),
                "sha": observed_blob,
            }
        if head_after_return is not None:
            self.head = head_after_return

    def __call__(self, endpoint, body=None, allow_missing=False):
        self.calls.append(endpoint)
        if body is not None or endpoint == "graphql":
            self.writes.append(endpoint)
            raise AssertionError("read-only verifier attempted a write")
        base = f"repos/{REPOSITORY}/"
        if endpoint == base + "git/ref/heads/" + BRANCH:
            return {"object": {"sha": self.head}}
        if endpoint == base + f"contents/products/signal-sprint/manifest.json?ref={self.branch_ref}":
            raw = json.dumps({"slug": "signal-sprint", "kind": "game"}).encode()
            return {"encoding": "base64", "content": wrapped_base64(raw)}
        if endpoint == base + f"contents/proposals/signal-sprint.json?ref={self.branch_ref}":
            raw = json.dumps({
                "slug": "signal-sprint",
                "title": "Signal Sprint - Offline Route Puzzle",
            }).encode()
            return {"encoding": "base64", "content": base64.b64encode(raw).decode()}
        if endpoint == self.file_endpoint:
            if self.file is None and allow_missing:
                return None
            return self.file
        if endpoint == self.history_endpoint:
            return self.history
        if endpoint == base + "commits/" + self.commit_sha:
            return self.commit
        if endpoint == self.tree_endpoint:
            return self.tree
        raise AssertionError("unexpected GitHub read endpoint: " + endpoint)


class ReadOnlyGdkIdentityReturnTests(unittest.TestCase):
    def verify(self, fake, job=None, official=None, fingerprint=None):
        job = job or fake.job
        official = official or fake.official
        return ReadOnlyGdkIdentityReturnVerifier(fake).verify(
            job,
            fake.config,
            official,
            fake.package,
            fingerprint or canonical_hash(official),
        )

    def test_live_source_head_without_identity_file_is_explicit_hold(self):
        fake = FakeGitHub(head=SOURCE, file_state="missing")
        receipt = self.verify(fake)
        self.assertEqual(receipt["status"], "HOLD_APPROVED_IDENTITY_FILE_NOT_RETURNED")
        self.assertEqual(receipt["outcome"], "NOT_RETURNED")
        self.assertEqual(receipt["observed_branch_head_sha"], SOURCE)
        self.assertFalse(receipt["identity_file_exists"])
        self.assertEqual(receipt["expected_parent_sha"], SOURCE)
        self.assertEqual(receipt["github_write_calls"], 0)
        self.assertFalse(receipt["cas_write_performed"])
        self.assertEqual(fake.writes, [])
        self.assertNotIn("graphql", fake.calls)

    def test_exact_current_return_commit_is_reported_applied_from_reads(self):
        fake = FakeGitHub(head="b" * 40)
        receipt = self.verify(fake)
        self.assertEqual(receipt["status"], "APPLIED")
        self.assertEqual(receipt["outcome"], "APPLIED")
        self.assertEqual(receipt["identity_commit_sha"], "b" * 40)
        self.assertEqual(receipt["identity_commit_parent_shas"], [SOURCE])
        self.assertEqual(receipt["identity_file_git_blob_sha"], fake.blob_sha)
        self.assertEqual(receipt["computed_identity_file_git_blob_sha"], fake.blob_sha)
        self.assertEqual(receipt["tree_blob_sha"], fake.blob_sha)
        self.assertTrue(receipt["identity_file_bytes_match"])
        self.assertEqual(receipt["github_write_calls"], 0)
        self.assertEqual(fake.writes, [])

    def test_later_branch_head_with_unchanged_file_is_existing_verified(self):
        fake = FakeGitHub(head="d" * 40)
        receipt = self.verify(fake)
        self.assertEqual(receipt["status"], "EXISTING_VERIFIED")
        self.assertEqual(receipt["outcome"], "EXISTING_VERIFIED")
        self.assertNotEqual(receipt["observed_branch_head_sha"], receipt["identity_commit_sha"])
        self.assertEqual(receipt["identity_commit_parent_shas"], [SOURCE])
        self.assertTrue(receipt["identity_file_bytes_match"])
        self.assertEqual(fake.writes, [])

    def test_missing_file_with_path_history_is_conflict_not_not_returned(self):
        fake = FakeGitHub(head=SOURCE, file_state="missing")
        fake.history = [{"sha": "b" * 40}]
        receipt = self.verify(fake)
        self.assertEqual(receipt["outcome"], "CONFLICT")
        self.assertEqual(receipt["status"], "CONFLICT_APPROVED_IDENTITY_FILE_REMOVED_AFTER_RETURN")
        self.assertIn("PATH_HISTORY_SHOWS_RETURN", receipt["failure_reason"])
        self.assertEqual(receipt["identity_path_commit_history_count"], 1)
        self.assertEqual(fake.writes, [])

    def test_branch_drift_without_identity_file_is_conflict(self):
        fake = FakeGitHub(head="d" * 40, file_state="missing")
        receipt = self.verify(fake)
        self.assertEqual(receipt["status"], "CONFLICT_BRANCH_DRIFT_WITHOUT_IDENTITY")
        self.assertEqual(receipt["outcome"], "CONFLICT")
        self.assertEqual(receipt["observed_branch_head_sha"], "d" * 40)
        self.assertEqual(fake.writes, [])

    def test_changed_identity_bytes_are_conflict(self):
        fake = FakeGitHub(file_state="changed")
        receipt = self.verify(fake)
        self.assertEqual(receipt["status"], "CONFLICT")
        self.assertIn("BYTES_MISMATCH", receipt["failure_reason"])
        self.assertFalse(receipt["identity_file_bytes_match"])
        self.assertEqual(fake.writes, [])

    def test_changed_git_blob_sha_is_conflict(self):
        fake = FakeGitHub(file_state="bad_blob_sha")
        receipt = self.verify(fake)
        self.assertEqual(receipt["status"], "CONFLICT")
        self.assertIn("GIT_BLOB_OR_SIZE_MISMATCH", receipt["failure_reason"])
        self.assertEqual(fake.writes, [])

    def test_stale_parent_sha_is_conflict(self):
        fake = FakeGitHub(parent_sha="d" * 40)
        receipt = self.verify(fake)
        self.assertEqual(receipt["status"], "CONFLICT")
        self.assertIn("PARENT_SHA_MISMATCH", receipt["failure_reason"])
        self.assertEqual(fake.writes, [])

    def test_source_request_or_branch_drift_is_rejected_before_api(self):
        fake = FakeGitHub()
        cases = (
            current_job(source_sha="a" * 40, request_id="game-signal-sprint-" + "a" * 40),
            current_job(request_id="game-signal-sprint-unreviewed-request"),
            current_job(source_branch="codex/unreviewed-signal-sprint-branch"),
        )
        for bad_job in cases:
            with self.subTest(request_id=bad_job.request_id, source=bad_job.source_sha):
                receipt = self.verify(fake, job=bad_job)
                self.assertEqual(receipt["outcome"], "CONFLICT")
                self.assertEqual(fake.calls, [])

    def test_identity_fingerprint_mismatch_is_rejected_before_api(self):
        fake = FakeGitHub()
        receipt = self.verify(fake, fingerprint="f" * 64)
        self.assertEqual(receipt["outcome"], "CONFLICT")
        self.assertIn("FINGERPRINT_MISMATCH", receipt["failure_reason"])
        self.assertEqual(fake.calls, [])

    def test_idempotent_read_replay_never_adds_a_write(self):
        fake = FakeGitHub(head="d" * 40)
        first = self.verify(fake)
        calls_after_first = len(fake.calls)
        second = self.verify(fake)
        self.assertEqual(first["outcome"], "EXISTING_VERIFIED")
        self.assertEqual(second["outcome"], "EXISTING_VERIFIED")
        self.assertGreater(len(fake.calls), calls_after_first)
        self.assertEqual(fake.writes, [])
        self.assertEqual(first["github_write_calls"], 0)
        self.assertEqual(second["github_write_calls"], 0)

    def test_git_blob_sha_uses_git_blob_header_not_raw_sha1(self):
        raw = b"Signal Sprint\n"
        expected = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        self.assertEqual(git_blob_sha(raw), expected)


if __name__ == "__main__":
    unittest.main()
