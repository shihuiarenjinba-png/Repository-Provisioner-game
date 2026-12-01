import hashlib
import json
from pathlib import Path
import struct
import tempfile
import unittest
import zlib

import gdk_current_lineage_post_identity_preflight as g

ROOT=Path(__file__).resolve().parents[1]
E=ROOT/"evidence"
PREVIEW=json.loads((E/"signal-sprint-gdk-identity-return-preview.json").read_text())
SDK_HOLD=json.loads((E/"gdk-sdk-capability.json").read_text())
REV_HOLD=json.loads((E/"cloud-revision-preflight.json").read_text())

def seal(d,field="receipt_sha256"):
    d=dict(d); d.pop(field,None); d[field]=g.canon(d); return d

def png(w,h):
    def chunk(t,b): return struct.pack(">I",len(b))+t+b+struct.pack(">I",zlib.crc32(t+b))
    ihdr=struct.pack(">IIBBBBB",w,h,8,2,0,0,0)
    raw=(b"\0"+b"\0"*(w*3))*h
    return g.PNG+chunk(b"IHDR",ihdr)+chunk(b"IDAT",zlib.compress(raw))+chunk(b"IEND",b"")

def identity_bytes(p=PREVIEW):
    i=p["identity_reference"]["identifiers"]; b=p["build_provenance"]
    d={"schema_version":"1.0","reviewed":True,"request_id":g.REQUEST,"product_type":"GAME",
      "slug":"signal-sprint","source_factory":"AI-Game-Factory","source_repository":g.REPO,
      "source_branch":g.BRANCH,"source_sha":g.SOURCE,"verified_source_sha":g.SOURCE,
      "package_sha256":b["exe_sha256"],"package_family_name":i["package_family_name"],
      "package_sid":i["package_sid"],"signature_status":"NOTSIGNED","store_id":i["store_id"],
      "name":i["name"],"publisher":i["publisher"],"source":"partner_center_user_provided",
      "identity_source":"USER_PROVIDED_PARTNER_CENTER","provided_at":g.PROVIDED_AT,
      "packaging_family":"GDK","publisher_display_name":i["publisher_display_name"],
      "xbox_title_id":i["xbox_title_id"],"xbox_scid":i["xbox_scid"],"msa_app_id":i["msa_app_id"]}
    return (json.dumps(d,ensure_ascii=False,indent=2)+"\n").encode()

def complete(tmp):
    raw=identity_bytes(); ih=g.sha(raw); cas_sha="b"*40
    cas={"schema":"signal-sprint-current-gdk-cas-return-v1","status":"APPLIED","repository":g.REPO,
      "branch":g.BRANCH,"path":g.IDENTITY_PATH,"request_id":g.REQUEST,"source_sha":g.SOURCE,
      "expected_head":g.SOURCE,"identity_file_sha256":ih,"identity_reference_fingerprint_sha256":g.FINGERPRINT,
      "commit_parent_sha":g.SOURCE,"changed_paths":[g.IDENTITY_PATH],"commit_verified":True,
      "commit_sha":cas_sha,"branch_head_sha":cas_sha,"cas_write_performed":True,"github_write_calls":1,
      "central_ledger_modified":False,"ordinary_msix_allowed":False,"packaging_family":"GDK"}
    ver=seal({"schema":"signal-sprint-current-gdk-version-approval-v1","decision":"APPROVED",
      "partner_center_selection":"GDK_GAME","request_id":g.REQUEST,"source_sha":g.SOURCE,
      "identity_file_sha256":ih,"package_version":"4.2.1.0","approval_reference":"SYNTHETIC_FIXTURE_ONLY",
      "reviewed_by":"Fixture Reviewer","reviewed_at":"2026-12-02T00:00:00+00:00"})
    files={n:png(*dims) for n,dims in g.ASSETS.items()}
    rec={n:{"filename":n,"width":dims[0],"height":dims[1],"sha256":g.sha(files[n])} for n,dims in g.ASSETS.items()}
    manifest={"schema":"signal-sprint-current-gdk-assets-v1","decision":"APPROVED",
      "partner_center_selection":"GDK_GAME","request_id":g.REQUEST,"source_sha":g.SOURCE,
      "identity_file_sha256":ih,"package_version":ver["package_version"],"assets":rec,
      "reviewed_by":"Fixture Reviewer","reviewed_at":"2026-12-02T00:00:00+00:00",
      "approval_reference":"SYNTHETIC_FIXTURE_ONLY"}
    manifest["manifest_sha256"]=g.canon(manifest)
    root=Path(tmp)/"sdk"; b=root/"bin"; b.mkdir(parents=True)
    makepkg=b/"makepkg.exe"; validator=b/"SubmissionValidator.exe"
    makepkg.write_bytes(b"synthetic makepkg"); validator.write_bytes(b"synthetic validator")
    def tool(p):
        h=hashlib.sha256(p.read_bytes()).hexdigest()
        return {"path":str(p),"sha256":h,"approved_sha256":h,"signature_status":"Valid",
                "signer_organization":"Microsoft Corporation"}
    sdk={"schema":"signal-sprint-gdk-sdk-capability-v1","status":"PASS_GDK_SDK_TOOLCHAIN_VERIFIED",
      "build_run_id":PREVIEW["build_provenance"]["run_id"],"workflow_head_sha":PREVIEW["build_provenance"]["workflow_head_sha"],
      "host_os":"Windows","runner_scope":"WINDOWS_HOST_ONLY_NOT_PHYSICAL_GUI","read_only":True,
      "sdk_root":str(root),"sdk_version":"10.0.26100.1","approved_sdk_version":"10.0.26100.1",
      "sdk_approval_reference":"SYNTHETIC_FIXTURE_ONLY","makepkg":tool(makepkg),"submission_validator":tool(validator),
      **{k:False for k in ("makepkg_executed","submission_validator_executed","sdk_validation_executed",
        "package_built","msixvc2_built","signing_performed","store_submitted","physical_gui_verified",
        "gdk_package_verified","ordinary_msix_allowed")}}
    pkg=b"SYNTHETIC-MSIXVC2-BYTES-NOT-A-REAL-PACKAGE"; ph=g.sha(pkg); ah=manifest["manifest_sha256"]
    msix={"schema":"signal-sprint-current-gdk-msixvc2-artifact-v1","status":"PASS_MSIXVC2_ARTIFACT_BYTES_VERIFIED",
      "partner_center_selection":"GDK_GAME","packaging_family":"GDK","package_format":"MSIXVC2",
      "request_id":g.REQUEST,"source_sha":g.SOURCE,"source_branch":g.BRANCH,"identity_file_sha256":ih,
      "cas_commit_sha":cas_sha,"package_version":ver["package_version"],"asset_manifest_sha256":ah,
      "sdk_version":sdk["sdk_version"],"artifact_id":987654321,"artifact_sha256":ph,"artifact_size_bytes":len(pkg),
      "ordinary_msix_allowed":False,"physical_gui_verified":False,"store_submitted":False}
    signing={"schema":"signal-sprint-current-gdk-signing-v1","status":"PASS_GDK_SIGNING_VERIFIED",
      "artifact_sha256":ph,"signature_verified":True,"signer_organization":"Microsoft Corporation","store_submitted":False}
    head=PREVIEW["build_provenance"]["workflow_head_sha"]
    revision={"schema":"signal-sprint-cloud-revision-preflight-v2","product_source":g.SOURCE,
      "required_revision":g.WIN_LOSE,"workflow_head_sha":head,"actual_workflow_head_sha":head,
      "actions_run_id":46724918222,"source_exists":True,"revision_exists":True,"revision_included":True,
      "physical_gui_verified":False,"product_acceptance":False}
    gui={"schema":"signal-sprint-gdk-physical-gui-v1","source_sha":g.SOURCE,
      "exe_sha256":PREVIEW["build_provenance"]["exe_sha256"],"workflow_head_sha":head,"actions_run_id":46724918223,"physical_gui_verified":True,
      "ja_en_uia_verified":True,"lost_state_verified":True,"human_qa_verified":True,"product_acceptance":False}
    return raw,cas,ver,manifest,files,sdk,msix,{"sha256":ph,"size_bytes":len(pkg)},signing,revision,gui

class PostIdentityGdkTests(unittest.TestCase):
    def test_current_snapshot_reuses_identity_reference_and_emits_independent_holds(self):
        r=g.assess(PREVIEW,sdk=SDK_HOLD,revision=REV_HOLD)
        self.assertEqual(r["status"],"HOLD_POST_IDENTITY_PACKAGE_PREREQUISITES")
        self.assertEqual(r["gates"]["identity_reference"]["status"],"PASS")
        self.assertTrue(r["identity_reference_reused"]); self.assertFalse(r["identity_request_again_required"])
        self.assertEqual(r["gates"]["approved_identity_file"]["reason"],"HOLD_APPROVED_IDENTITY_FILE_NOT_RETURNED")
        self.assertEqual(r["gates"]["sdk_toolchain"]["reason"],"HOLD_GDK_SDK_ROOT_NOT_FOUND")
        self.assertEqual(r["gates"]["functional_win_lose_revision"]["reason"],"HOLD_REQUIRED_WIN_LOSE_REVISION_NOT_IN_FROZEN_SOURCE")
        self.assertEqual(r["first_missing_condition"],"approved_identity_file")
        self.assertEqual(r["first_missing_reason"],"HOLD_APPROVED_IDENTITY_FILE_NOT_RETURNED")
        self.assertFalse(r["ordinary_msix_allowed"]); self.assertFalse(r["authorization"]["gdk_package_authorized"])

    def test_preview_sha_and_source_lineage_are_fail_closed(self):
        bad=dict(PREVIEW); bad["source_sha"]="c"*40
        self.assertEqual(g.assess(bad)["status"],"CONFLICT_IDENTITY_PREVIEW_INVALID")
        bad=json.loads(json.dumps(PREVIEW)); bad["source_sha"]="c058cbf7fe38e02d929c67d047d717ff74bd522e"
        bad["receipt_sha256"]=g.canon({k:v for k,v in bad.items() if k!="receipt_sha256"})
        with self.assertRaises(g.Conflict): g.preview_ok(bad)

    def test_identity_bytes_match_user_reference_and_measured_exe(self):
        raw=identity_bytes(); self.assertEqual(g.identity_ok(raw,PREVIEW),g.sha(raw))
        d=json.loads(raw); d["version"]="4.2.1.0"
        with self.assertRaises(g.Conflict): g.identity_ok(json.dumps(d).encode(),PREVIEW)

    def test_cas_receipt_is_current_source_single_file_and_hash_bound(self):
        with tempfile.TemporaryDirectory() as td:
            raw,cas,*_=complete(td); ih=g.sha(raw)
            self.assertEqual(g.cas_ok(cas,ih),"b"*40)
            with self.assertRaises(g.Conflict): g.cas_ok(dict(cas,changed_paths=[g.IDENTITY_PATH,"README.md"]),ih)
            with self.assertRaises(g.Hold): g.cas_ok(None,ih)

    def test_version_requires_explicit_four_part_a_b_c_zero(self):
        with tempfile.TemporaryDirectory() as td:
            raw,cas,ver,*_=complete(td); ih=g.sha(raw)
            self.assertEqual(g.version_ok(ver,ih),"4.2.1.0")
            for v in ("4.2.1","4.2.1.5","0.2.1.0","99999.2.1.0","4.2.65536.0"):
                bad=seal({**{k:x for k,x in ver.items() if k!="receipt_sha256"},"package_version":v})
                with self.subTest(v=v),self.assertRaises(g.Hold): g.version_ok(bad,ih)

    def test_assets_require_exact_four_pngs_and_actual_hashes(self):
        with tempfile.TemporaryDirectory() as td:
            raw,cas,ver,m,files,*_=complete(td); ih=g.sha(raw)
            self.assertEqual(g.assets_ok(m,files,ih,ver["package_version"]),m["manifest_sha256"])
            bad=dict(files); bad["StoreLogo.png"]=png(99,100)
            with self.assertRaises(g.Conflict): g.assets_ok(m,bad,ih,ver["package_version"])

    def test_sdk_requires_exact_head_existing_root_approved_hash_and_microsoft_signature(self):
        with tempfile.TemporaryDirectory() as td:
            *_,sdk,msix,pkg,sign,rev,gui=complete(td)
            self.assertEqual(g.sdk_ok(sdk,PREVIEW),sdk["sdk_version"])
            with self.assertRaises(g.Conflict): g.sdk_ok(dict(sdk,workflow_head_sha="0"*40),PREVIEW)
            bad=json.loads(json.dumps(sdk)); bad["makepkg"]["approved_sha256"]="0"*64
            with self.assertRaises(g.Conflict): g.sdk_ok(bad,PREVIEW)

    def test_msixvc2_sha_and_route_are_verified(self):
        with tempfile.TemporaryDirectory() as td:
            raw,cas,ver,m,files,sdk,msix,pkg,*_=complete(td)
            ih=g.sha(raw); cs=g.cas_ok(cas,ih); ah=g.assets_ok(m,files,ih,ver["package_version"]); sv=g.sdk_ok(sdk,PREVIEW)
            self.assertEqual(g.msixvc2_ok(msix,pkg,ih,cs,ver["package_version"],ah,sv),pkg["sha256"])
            with self.assertRaises(g.Conflict): g.msixvc2_ok(dict(msix,package_format="MSIX"),pkg,ih,cs,ver["package_version"],ah,sv)
            with self.assertRaises(g.Conflict): g.msixvc2_ok(msix,{"sha256":"0"*64,"size_bytes":pkg["size_bytes"]},ih,cs,ver["package_version"],ah,sv)

    def test_revision_mismatch_and_physical_gui_are_separate(self):
        with self.assertRaisesRegex(g.Hold,"REVISION_NOT_IN_FROZEN_SOURCE"): g.revision_ok(REV_HOLD,PREVIEW)
        with self.assertRaisesRegex(g.Hold,"PHYSICAL_GDK_GUI_RECEIPT_MISSING"): g.gui_ok(None,PREVIEW)
        with tempfile.TemporaryDirectory() as td:
            *_,gui=complete(td)
            with self.assertRaises(g.Conflict): g.gui_ok(dict(gui,workflow_head_sha="0"*40),PREVIEW)

    def test_synthetic_complete_fixture_is_only_preflight_not_package_acceptance(self):
        with tempfile.TemporaryDirectory() as td:
            raw,cas,ver,m,files,sdk,msix,pkg,sign,rev,gui=complete(td)
            r=g.assess(PREVIEW,raw,cas,ver,m,files,sdk,msix,pkg,sign,rev,gui)
            self.assertEqual(r["status"],"PASS_POST_IDENTITY_PACKAGE_PREFLIGHT_ONLY")
            self.assertTrue(r["package_inputs_ready"]); self.assertTrue(r["delivery_gates_ready"])
            self.assertFalse(r["gdk_package_verified"]); self.assertFalse(r["product_acceptance"])
            self.assertFalse(r["ordinary_msix_allowed"]); self.assertFalse(r["authorization"]["gdk_package_authorized"])

    def test_cloud_pass_without_physical_receipt_never_becomes_gui_pass(self):
        with tempfile.TemporaryDirectory() as td:
            raw,cas,ver,m,files,sdk,msix,pkg,sign,rev,gui=complete(td)
            r=g.assess(PREVIEW,raw,cas,ver,m,files,sdk,msix,pkg,sign,rev,None)
            self.assertEqual(r["gates"]["physical_gui_human_qa"]["reason"],"HOLD_PHYSICAL_GDK_GUI_RECEIPT_MISSING")
            self.assertFalse(r["physical_gui_verified"]); self.assertFalse(r["product_acceptance"])

if __name__=="__main__": unittest.main()
