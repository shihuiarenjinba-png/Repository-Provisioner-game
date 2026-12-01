"""Read-only current-1a349 GDK post-Identity package preflight."""
import argparse
import hashlib
import json
import re
import struct
import zlib
from pathlib import Path

SOURCE = "1a349faa41663c417c40710140a4d50c79b62b78"
PR30 = "a377043d3c9ab0c71d9a100cdb841dd7000313b9"
REQUEST = "game-signal-sprint-" + SOURCE
BRANCH = "codex/signal-sprint-frozen-source-ref-20261124"
REPO = "shihuiarenjinba-png/AI-Game-Factory"
IDENTITY_PATH = "products/signal-sprint/store/approved-identity.json"
WIN_LOSE = "9ccd7ff4389b3ca0e45c8407d7369a00f4302cf2"
FINGERPRINT = "3c5a100f6d9f123e43b18b060e017d2fae3cbabd2d0c9ef55fa9492a8919b3a0"
PROVIDED_AT = "2026-10-28T10:49:00+09:00"
IDS = {
    "store_id": "9N21MJM7S57P", "name": "OkinawaDesktopTools.SignalSprint",
    "publisher": "CN=46263F21-A700-41DB-8C9B-114C22FB82FC",
    "publisher_display_name": "Okinawa Desktop Tools",
    "package_family_name": "OkinawaDesktopTools.SignalSprint_j8yefg9jgfh58",
    "package_sid": "S-1-15-2-1437967488-3265478925-1925977903-994526844-2895000717-1943620661-378024715",
    "xbox_title_id": "68721417", "xbox_scid": "00000000-0000-0000-0000-000068721417",
    "msa_app_id": "39852fc3-fa46-4bda-88aa-b35385488ced",
}
ASSETS = {"StoreLogo.png": (100,100), "Logo.png": (150,150),
          "SmallLogo.png": (44,44), "SplashScreen.png": (1920,1080)}
HEX64 = re.compile(r"^[0-9a-f]{64}$")
HEX40 = re.compile(r"^[0-9a-f]{40}$")
VERSION = re.compile(r"^(0|[1-9][0-9]{0,4})\.(0|[1-9][0-9]{0,4})\.(0|[1-9][0-9]{0,4})\.0$")
PNG = b"\x89PNG\r\n\x1a\n"

class Hold(Exception): pass
class Conflict(Exception): pass

def sha(b): return hashlib.sha256(b).hexdigest()
def file_digest(path,limit=4_294_967_296):
    p=Path(path)
    if p.is_symlink(): raise Conflict("CONFLICT_ARTIFACT_SYMLINK:"+p.name)
    if not p.exists() or not p.is_file(): raise Hold("HOLD_ARTIFACT_NOT_FOUND:"+p.name)
    before=p.stat()
    require(0 < before.st_size <= limit,"HOLD_ARTIFACT_SIZE_INVALID")
    h=hashlib.sha256()
    with p.open("rb") as stream:
        for chunk in iter(lambda:stream.read(1024*1024),b""): h.update(chunk)
    after=p.stat()
    require(before.st_size==after.st_size and before.st_mtime_ns==after.st_mtime_ns
            and before.st_ino==after.st_ino,"CONFLICT_ARTIFACT_CHANGED_WHILE_HASHING",True)
    return {"sha256":h.hexdigest(),"size_bytes":before.st_size}
def canon(v): return sha(json.dumps(v, sort_keys=True, separators=(",",":"), ensure_ascii=False).encode())
def require(ok, code, conflict=False):
    if not ok: raise (Conflict if conflict or code.startswith("CONFLICT_") else Hold)(code)

def load_bytes(path, limit=1_048_576):
    if path is None: return None
    p=Path(path)
    if p.is_symlink(): raise Conflict("CONFLICT_FILE_SYMLINK:"+p.name)
    if not p.exists(): raise Hold("HOLD_FILE_NOT_PRESENT:"+p.name)
    require(p.is_file(), "CONFLICT_FILE_NOT_REGULAR:"+p.name)
    require(0 < p.stat().st_size <= limit, "CONFLICT_FILE_SIZE_INVALID:"+p.name, True)
    return p.read_bytes()

def pairs_unique(pairs):
    d={}
    for k,v in pairs:
        if k in d: raise ValueError("duplicate key")
        d[k]=v
    return d

def load_json(path):
    raw=load_bytes(path)
    if raw is None: return None
    return load_json_bytes(raw)

def load_json_bytes(raw):
    try: v=json.loads(raw.decode("utf-8-sig"), object_pairs_hook=pairs_unique)
    except (ValueError, UnicodeError) as e: raise Conflict("CONFLICT_JSON_INVALID_OR_DUPLICATE_KEYS") from e
    require(isinstance(v,dict), "CONFLICT_JSON_ROOT_NOT_OBJECT", True)
    return v

def preview_ok(p):
    require(isinstance(p,dict), "HOLD_IDENTITY_PREVIEW_MISSING")
    h=p.get("receipt_sha256"); body=dict(p); body.pop("receipt_sha256",None)
    require(isinstance(h,str) and HEX64.fullmatch(h) and canon(body)==h, "CONFLICT_IDENTITY_PREVIEW_SHA_MISMATCH", True)
    fixed={"schema":"signal-sprint-gdk-identity-return-preview-v1",
      "status":"CHECK_ONLY_SOURCE_BOUND_IDENTITY_RETURN_PREVIEW","scope":"IDENTITY_ONLY",
      "request_id":REQUEST,"product_type":"GAME","source_factory":"AI-Game-Factory",
      "source_repository":REPO,"source_branch":BRANCH,"source_sha":SOURCE,
      "lineage":"CURRENT_1A349","registration_family":"GDK",
      "next_stage":"EXPLICIT_CAS_REVIEW_REQUIRED"}
    for k,v in fixed.items(): require(p.get(k)==v,"CONFLICT_PREVIEW_LINEAGE:"+k,True)
    ident=p.get("identity_reference") or {}
    require(ident.get("type")=="USER_PROVIDED_PARTNER_CENTER" and ident.get("provided_at")==PROVIDED_AT
            and ident.get("identifiers")==IDS and ident.get("fingerprint_sha256")==FINGERPRINT,
            "CONFLICT_USER_PROVIDED_IDENTITY_REFERENCE_MISMATCH",True)
    ip={"request_id":REQUEST,"product_type":"GAME","slug":"signal-sprint","source_sha":SOURCE,
        "identity_source":ident["type"],"provided_at":PROVIDED_AT,**IDS,"packaging_family":"GDK"}
    require(canon(ip)==FINGERPRINT,"CONFLICT_IDENTITY_FINGERPRINT_MISMATCH",True)
    target=p.get("return_target") or {}
    require(target=={"repository":REPO,"branch":BRANCH,"path":IDENTITY_PATH,
                     "operation":"ADD_ONLY_ATOMIC_GITHUB_RETURN","expected_head":SOURCE},
            "CONFLICT_IDENTITY_RETURN_TARGET_MISMATCH",True)
    req=p.get("request_provenance") or {}
    ra=req.get("readiness_artifact") or {}
    require(req.get("request_id")==REQUEST and req.get("source_sha")==SOURCE
            and req.get("request_generated") is True and req.get("request_submitted") is False
            and req.get("dry_run_only") is True and ra.get("name")=="signal-sprint-gdk-package-readiness"
            and type(ra.get("artifact_id")) is int and ra["artifact_id"]>0
            and HEX64.fullmatch(str(ra.get("zip_sha256","")))
            and HEX64.fullmatch(str(req.get("readiness_file_sha256","")))
            and HEX64.fullmatch(str(req.get("request_payload_sha256",""))),
            "CONFLICT_IDENTITY_PREVIEW_REQUEST_BINDING",True)
    b=p.get("build_provenance") or {}
    require(b.get("status")=="PASS_INDEPENDENT_BUILD_ONLY" and b.get("source_sha")==SOURCE
            and b.get("pr30_source_sha")==PR30 and b.get("run_status")=="completed"
            and b.get("run_conclusion")=="success" and b.get("completed_run_required") is True
            and b.get("independent_build_verified") is True and b.get("build_provenance_verified") is True
            and b.get("physical_gui_verified") is False and b.get("gdk_package_verified") is False
            and b.get("msix_status")=="NOT_BUILT" and b.get("product_acceptance") is False,
            "CONFLICT_BUILD_ATTESTATION_OR_GATE_SEPARATION",True)
    require(type(b.get("run_id")) is int and b["run_id"]>0 and type(b.get("exe_artifact_id")) is int
            and b["exe_artifact_id"]>0 and HEX40.fullmatch(str(b.get("workflow_head_sha","")))
            and HEX64.fullmatch(str(b.get("exe_sha256",""))) and type(b.get("exe_size_bytes")) is int
            and b["exe_size_bytes"]>0 and HEX64.fullmatch(str(b.get("exe_artifact_zip_sha256","")))
            and b.get("run_url")==f"https://github.com/{REPO}/actions/runs/{b['run_id']}",
            "CONFLICT_BUILD_EXE_BINDING_INVALID",True)
    att=b.get("attestation_artifact") or {}
    require(att.get("name")=="signal-sprint-completed-build-attestation"
            and type(att.get("artifact_id")) is int and att["artifact_id"]>0
            and HEX64.fullmatch(str(att.get("zip_sha256",""))) and type(att.get("zip_size_bytes")) is int
            and att["zip_size_bytes"]>0 and HEX64.fullmatch(str(b.get("attestation_file_sha256","")))
            and type(b.get("build_proof_artifact_id")) is int and b["build_proof_artifact_id"]>0
            and re.fullmatch(r"sha256:[0-9a-f]{64}",str(b.get("build_proof_artifact_digest","")))
            and type(b.get("build_proof_artifact_zip_size_bytes")) is int
            and b["build_proof_artifact_zip_size_bytes"]>0,
            "CONFLICT_BUILD_ATTESTATION_ARTIFACT_BINDING",True)
    auth=p.get("authorization") or {}; gates=p.get("gates") or {}
    require(auth.get("dry_run") is True and auth.get("apply_requested") is False
            and auth.get("request_submitted") is False and auth.get("cas_status")=="NOT_APPLIED"
            and auth.get("cas_write_performed") is False and auth.get("github_api_calls")==0
            and auth.get("github_write_calls")==0 and auth.get("central_ledger_modified") is False
            and gates.get("physical_gui_verified") is False and gates.get("gdk_package_verified") is False
            and gates.get("msix_status")=="NOT_BUILT" and gates.get("product_acceptance") is False
            and gates.get("ordinary_msix_allowed") is False and "version" not in p,
            "CONFLICT_PREVIEW_SIDE_EFFECT_OR_FALSE_GATE",True)
    return {"exe_sha256":b["exe_sha256"],"workflow_head_sha":b["workflow_head_sha"],
            "build_run_id":b["run_id"],"preview_receipt_sha256":h}

def identity_ok(raw,p):
    if raw is None: raise Hold("HOLD_APPROVED_IDENTITY_FILE_NOT_RETURNED")
    v=load_json_bytes(raw); i=p["identity_reference"]["identifiers"]; b=p["build_provenance"]
    exp={"schema_version":"1.0","reviewed":True,"request_id":REQUEST,"product_type":"GAME",
      "slug":"signal-sprint","source_factory":"AI-Game-Factory","source_repository":REPO,
      "source_branch":BRANCH,"source_sha":SOURCE,"verified_source_sha":SOURCE,
      "package_sha256":b["exe_sha256"],"package_family_name":i["package_family_name"],
      "package_sid":i["package_sid"],"signature_status":"NOTSIGNED","store_id":i["store_id"],
      "name":i["name"],"publisher":i["publisher"],"source":"partner_center_user_provided",
      "identity_source":"USER_PROVIDED_PARTNER_CENTER","provided_at":PROVIDED_AT,
      "packaging_family":"GDK","publisher_display_name":i["publisher_display_name"],
      "xbox_title_id":i["xbox_title_id"],"xbox_scid":i["xbox_scid"],"msa_app_id":i["msa_app_id"]}
    require(set(v)==set(exp),"CONFLICT_APPROVED_IDENTITY_SCHEMA_OR_VERSION_FIELD",True)
    for k,x in exp.items(): require(type(v.get(k)) is type(x) and v[k]==x,"CONFLICT_APPROVED_IDENTITY_FIELD:"+k,True)
    return sha(raw)

def cas_ok(r,identity_sha):
    if r is None: raise Hold("HOLD_CAS_RETURN_RECEIPT_NOT_PRESENT")
    if identity_sha is None: raise Hold("HOLD_CAS_REQUIRES_APPROVED_IDENTITY_FILE")
    exp={"schema":"signal-sprint-current-gdk-cas-return-v1","status":"APPLIED","repository":REPO,
      "branch":BRANCH,"path":IDENTITY_PATH,"request_id":REQUEST,"source_sha":SOURCE,
      "expected_head":SOURCE,"identity_file_sha256":identity_sha,"identity_reference_fingerprint_sha256":FINGERPRINT,
      "commit_parent_sha":SOURCE,"changed_paths":[IDENTITY_PATH],"commit_verified":True,
      "cas_write_performed":True,"github_write_calls":1,"central_ledger_modified":False,
      "ordinary_msix_allowed":False,"packaging_family":"GDK"}
    for k,x in exp.items(): require(type(r.get(k)) is type(x) and r[k]==x,"CONFLICT_CAS_RECEIPT:"+k,True)
    c=r.get("commit_sha"); require(isinstance(c,str) and HEX40.fullmatch(c) and r.get("branch_head_sha")==c,
                                     "CONFLICT_CAS_COMMIT_SHA",True)
    return c

def version_ok(r,identity_sha):
    if r is None: raise Hold("HOLD_EXPLICIT_GDK_VERSION_APPROVAL_MISSING")
    if identity_sha is None: raise Hold("HOLD_VERSION_REQUIRES_APPROVED_IDENTITY_FILE")
    require(r.get("schema")=="signal-sprint-current-gdk-version-approval-v1"
            and r.get("decision")=="APPROVED" and r.get("partner_center_selection")=="GDK_GAME",
            "CONFLICT_VERSION_APPROVAL_SCHEMA_OR_ROUTE",True)
    for k,x in (("request_id",REQUEST),("source_sha",SOURCE),("identity_file_sha256",identity_sha)):
        require(r.get(k)==x,"CONFLICT_VERSION_APPROVAL_BINDING:"+k,True)
    v=r.get("package_version"); require(isinstance(v,str) and VERSION.fullmatch(v),"HOLD_GDK_VERSION_MUST_BE_A_B_C_0")
    parts=list(map(int,v.split("."))); require(parts[0]>0 and all(x<=65535 for x in parts),"HOLD_GDK_VERSION_COMPONENT_RANGE")
    require(r.get("reviewed_by") and r.get("approval_reference") and r.get("reviewed_at"),"HOLD_VERSION_REVIEW_PROVENANCE_MISSING")
    body=dict(r); h=body.pop("receipt_sha256",None)
    require(isinstance(h,str) and HEX64.fullmatch(h) and canon(body)==h,"CONFLICT_VERSION_RECEIPT_SHA",True)
    return v

def png_size(raw):
    require(raw.startswith(PNG) and len(raw)>=24,"CONFLICT_ASSET_NOT_PNG",True)
    return struct.unpack(">II",raw[16:24])

def assets_ok(m,files,identity_sha,version):
    if m is None: raise Hold("HOLD_APPROVED_GDK_ASSET_MANIFEST_MISSING")
    require(m.get("schema")=="signal-sprint-current-gdk-assets-v1" and m.get("decision")=="APPROVED"
            and m.get("partner_center_selection")=="GDK_GAME","CONFLICT_ASSET_MANIFEST_SCHEMA",True)
    for k,x in (("request_id",REQUEST),("source_sha",SOURCE),("identity_file_sha256",identity_sha),("package_version",version)):
        require(m.get(k)==x,"CONFLICT_ASSET_MANIFEST_BINDING:"+k,True)
    body=dict(m); h=body.pop("manifest_sha256",None)
    require(isinstance(h,str) and HEX64.fullmatch(h) and canon(body)==h,"CONFLICT_ASSET_MANIFEST_SHA",True)
    a=m.get("assets") or {}; require(set(a)==set(ASSETS),"CONFLICT_ASSET_INVENTORY",True)
    if files is None: raise Hold("HOLD_APPROVED_GDK_ASSET_BYTES_NOT_STAGED")
    require(set(files)==set(ASSETS),"CONFLICT_ASSET_BYTES_INVENTORY",True)
    for name,dims in ASSETS.items():
        rec=a[name]; raw=files[name]
        require(rec.get("filename")==name and (rec.get("width"),rec.get("height"))==dims
                and rec.get("sha256")==sha(raw),"CONFLICT_ASSET_RECORD_OR_SHA:"+name,True)
        require(png_size(raw)==dims,"CONFLICT_ASSET_DIMENSIONS:"+name,True)
    return h

def sdk_ok(r,p):
    if r is None: raise Hold("HOLD_GDK_SDK_CAPABILITY_RECEIPT_MISSING")
    b=p["build_provenance"]
    require(r.get("schema")=="signal-sprint-gdk-sdk-capability-v1" and r.get("build_run_id")==b["run_id"]
            and r.get("workflow_head_sha")==b["workflow_head_sha"],"CONFLICT_SDK_EXACT_HEAD_BINDING",True)
    if r.get("status")=="HOLD_GDK_SDK_ROOT_NOT_FOUND": raise Hold("HOLD_GDK_SDK_ROOT_NOT_FOUND")
    require(r.get("status")=="PASS_GDK_SDK_TOOLCHAIN_VERIFIED" and r.get("host_os")=="Windows"
            and r.get("runner_scope")=="WINDOWS_HOST_ONLY_NOT_PHYSICAL_GUI" and r.get("read_only") is True,
            "HOLD_GDK_SDK_TOOLCHAIN_NOT_VERIFIED")
    root=Path(r.get("sdk_root","")); require(root.is_absolute() and root.is_dir() and not root.is_symlink(),"HOLD_GDK_SDK_ROOT_NOT_FOUND")
    ver=r.get("sdk_version"); require(ver and ver==r.get("approved_sdk_version") and r.get("sdk_approval_reference"),
                                        "HOLD_GDK_SDK_VERSION_NOT_APPROVED")
    for key in ("makepkg","submission_validator"):
        t=r.get(key) or {}; path=Path(t.get("path",""))
        require(path.is_absolute() and path.is_file() and not path.is_symlink(),"HOLD_GDK_"+key.upper()+"_NOT_FOUND")
        require(root.resolve() in path.resolve().parents and file_digest(path,1_000_000_000)["sha256"]==t.get("sha256")==t.get("approved_sha256"),
                "CONFLICT_GDK_"+key.upper()+"_SHA_OR_ROOT",True)
        require(t.get("signature_status")=="Valid" and t.get("signer_organization")=="Microsoft Corporation",
                "HOLD_GDK_"+key.upper()+"_SIGNATURE_NOT_VERIFIED")
    for k in ("makepkg_executed","submission_validator_executed","sdk_validation_executed","package_built",
              "msixvc2_built","signing_performed","store_submitted","physical_gui_verified","gdk_package_verified","ordinary_msix_allowed"):
        require(r.get(k) is False,"CONFLICT_SDK_PROBE_SIDE_EFFECT:"+k,True)
    return ver

def msixvc2_ok(r,artifact,identity_sha,cas_sha,version,asset_sha,sdk_version):
    if r is None: raise Hold("HOLD_GDK_MSIXVC2_ARTIFACT_NOT_BUILT")
    require(r.get("schema")=="signal-sprint-current-gdk-msixvc2-artifact-v1"
            and r.get("status")=="PASS_MSIXVC2_ARTIFACT_BYTES_VERIFIED"
            and r.get("partner_center_selection")=="GDK_GAME" and r.get("packaging_family")=="GDK"
            and r.get("package_format")=="MSIXVC2","CONFLICT_MSIXVC2_NOT_GDK_GAME",True)
    exp={"request_id":REQUEST,"source_sha":SOURCE,"source_branch":BRANCH,"identity_file_sha256":identity_sha,
         "cas_commit_sha":cas_sha,"package_version":version,"asset_manifest_sha256":asset_sha,
         "sdk_version":sdk_version,"ordinary_msix_allowed":False,"physical_gui_verified":False,"store_submitted":False}
    for k,x in exp.items(): require(type(r.get(k)) is type(x) and r[k]==x,"CONFLICT_MSIXVC2_BINDING:"+k,True)
    require(artifact is not None and r.get("artifact_sha256")==artifact["sha256"]
            and r.get("artifact_size_bytes")==artifact["size_bytes"] and type(r.get("artifact_id")) is int
            and r["artifact_id"]>0,"CONFLICT_MSIXVC2_ARTIFACT_SHA_OR_SIZE",True)
    return r["artifact_sha256"]

def assess(p,identity=None,cas=None,version=None,manifest=None,asset_files=None,sdk=None,
           package_receipt=None,package_hash=None,signing=None,revision=None,gui=None):
    pg=gate(preview_ok,p)
    if pg["status"]!="PASS": return {"schema":"signal-sprint-current-gdk-post-identity-preflight-v1",
      "status":"CONFLICT_IDENTITY_PREVIEW_INVALID","identity_reference":pg,"first_missing_condition":"IDENTITY_PREVIEW_INVALID",
      "ordinary_msix_allowed":False,"gdk_package_verified":False,"physical_gui_verified":False,"product_acceptance":False}
    ig=gate(identity_ok,identity,p); ih=ig.get("value")
    cg=gate(cas_ok,cas,ih); vg=gate(version_ok,version,ih)
    if manifest is None: ag={"status":"HOLD","reason":"HOLD_APPROVED_GDK_ASSET_MANIFEST_MISSING"}
    elif ig["status"]!="PASS" or vg["status"]!="PASS": ag={"status":"HOLD","reason":"HOLD_ASSETS_REQUIRE_IDENTITY_AND_VERSION"}
    else: ag=gate(assets_ok,manifest,asset_files,ih,vg["value"])
    sg=gate(sdk_ok,sdk,p); sv=sg.get("value")
    if package_receipt is None: mg={"status":"HOLD","reason":"HOLD_GDK_MSIXVC2_ARTIFACT_NOT_BUILT"}
    elif all(x["status"]=="PASS" for x in (ig,cg,vg,ag,sg)):
        mg=gate(msixvc2_ok,package_receipt,package_hash,ih,cg["value"],vg["value"],ag["value"],sv)
    else: mg={"status":"HOLD","reason":"HOLD_MSIXVC2_REQUIRES_CAS_VERSION_ASSETS_AND_SDK"}
    if mg["status"]=="PASS": ng=gate(signing_ok,signing,mg["value"])
    else: ng={"status":"HOLD","reason":"HOLD_SIGNING_REQUIRES_VERIFIED_MSIXVC2"}
    rg=gate(revision_ok,revision,p); gg=gate(gui_ok,gui,p)
    gates={"identity_reference":pg,"approved_identity_file":ig,"cas_receipt":cg,"package_version":vg,
      "approved_assets":ag,"sdk_toolchain":sg,"msixvc2_artifact":mg,"signing":ng,
      "functional_win_lose_revision":rg,"physical_gui_human_qa":gg}
    order=("approved_identity_file","cas_receipt","package_version","approved_assets","sdk_toolchain",
           "msixvc2_artifact","signing","functional_win_lose_revision","physical_gui_human_qa")
    missing=[k.upper()+":"+gates[k]["reason"] for k in order if gates[k]["status"]!="PASS"]
    first=next((k for k in order if gates[k]["status"]!="PASS"),None)
    inputs=all(gates[k]["status"]=="PASS" for k in order[:6])
    delivery=inputs and all(gates[k]["status"]=="PASS" for k in order[6:])
    conflict=any(x["status"]=="CONFLICT" for x in gates.values())
    status="CONFLICT_POST_IDENTITY_PACKAGE_EVIDENCE" if conflict else (
      "HOLD_POST_IDENTITY_PACKAGE_PREREQUISITES" if not inputs else
      "HOLD_FUNCTIONAL_OR_SIGNING_OR_PHYSICAL_GUI_GATE" if not delivery else "PASS_POST_IDENTITY_PACKAGE_PREFLIGHT_ONLY")
    return {"schema":"signal-sprint-current-gdk-post-identity-preflight-v1","status":status,
      "scope":"GDK_GAME_ONLY","source_sha":SOURCE,"request_id":REQUEST,"pr30_source_sha":PR30,
      "identity_reference_fingerprint_sha256":FINGERPRINT,"identity_reference_reused":True,
      "identity_request_again_required":False,"workflow_head_sha":p["build_provenance"]["workflow_head_sha"],
      "build_run_id":p["build_provenance"]["run_id"],"exe_sha256":p["build_provenance"]["exe_sha256"],
      "gates":gates,"package_inputs_ready":inputs,"delivery_gates_ready":delivery,
      "first_missing_condition":first,"first_missing_reason":gates[first]["reason"] if first else None,"missing_or_rejected":missing,
      "physical_gui_verified":gg["status"]=="PASS","gdk_package_verified":False,"product_acceptance":False,
      "ordinary_msix_allowed":False,"authorization":{"request_submitted":False,"cas_write_performed":False,
      "makepkg_executed":False,"sdk_executed":False,"signing_performed":False,"msixvc2_built":False,
      "store_submitted":False,"central_ledger_modified":False,"product_source_modified":False,
      "pr30_source_modified":False,"gdk_package_authorized":False},
      "next_stage":"RESOLVE_FIRST_MISSING_GDK_PREREQUISITE_THEN_RECHECK"}

def gate(fn,*args):
    try: return {"status":"PASS","reason":"VERIFIED","value":fn(*args)}
    except Hold as e: return {"status":"HOLD","reason":str(e)}
    except (Conflict,KeyError,TypeError,ValueError,OSError) as e:
        return {"status":"CONFLICT","reason":str(e) if isinstance(e,Conflict) else "CONFLICT_INVALID_EVIDENCE:"+type(e).__name__}

def signing_ok(r,artifact_sha):
    if r is None: raise Hold("HOLD_GDK_SIGNING_EVIDENCE_MISSING")
    require(r.get("schema")=="signal-sprint-current-gdk-signing-v1" and r.get("status")=="PASS_GDK_SIGNING_VERIFIED"
      and r.get("artifact_sha256")==artifact_sha and r.get("signature_verified") is True
      and r.get("signer_organization")=="Microsoft Corporation" and r.get("store_submitted") is False,
      "CONFLICT_GDK_SIGNING_RECEIPT",True)
    return artifact_sha

def revision_ok(r,p):
    if r is None: raise Hold("HOLD_REQUIRED_WIN_LOSE_REVISION_RECEIPT_MISSING")
    b=p["build_provenance"]
    require(r.get("schema")=="signal-sprint-cloud-revision-preflight-v2" and r.get("product_source")==SOURCE
      and r.get("required_revision")==WIN_LOSE and r.get("workflow_head_sha")==b["workflow_head_sha"]
      and r.get("actual_workflow_head_sha")==b["workflow_head_sha"] and type(r.get("actions_run_id")) is int and r["actions_run_id"]>0
      and r.get("source_exists") is True and r.get("revision_exists") is True
      and r.get("physical_gui_verified") is False and r.get("product_acceptance") is False,
      "CONFLICT_WIN_LOSE_REVISION_RECEIPT_BINDING",True)
    require(r.get("revision_included") is True,"HOLD_REQUIRED_WIN_LOSE_REVISION_NOT_IN_FROZEN_SOURCE")
    return True

def gui_ok(r,p):
    if r is None: raise Hold("HOLD_PHYSICAL_GDK_GUI_RECEIPT_MISSING")
    require(r.get("schema")=="signal-sprint-gdk-physical-gui-v1" and r.get("source_sha")==SOURCE
      and r.get("exe_sha256")==p["build_provenance"]["exe_sha256"]
      and r.get("workflow_head_sha")==p["build_provenance"]["workflow_head_sha"]
      and type(r.get("actions_run_id")) is int and r["actions_run_id"]>0
      and r.get("physical_gui_verified") is True
      and r.get("ja_en_uia_verified") is True and r.get("lost_state_verified") is True
      and r.get("human_qa_verified") is True and r.get("product_acceptance") is False,
      "CONFLICT_PHYSICAL_GDK_GUI_RECEIPT",True)
    return True

def main():
    a=argparse.ArgumentParser(description=__doc__)
    for n in ("identity-preview","approved-identity","cas-receipt","version-approval","assets-manifest","assets-dir",
              "sdk-capability","msixvc2-receipt","msixvc2-artifact","signing-receipt","revision-preflight","physical-gui-receipt"):
        a.add_argument("--"+n)
    a.add_argument("--output",required=True); x=a.parse_args()
    try:
        p=load_json(x.identity_preview); ident=load_bytes(x.approved_identity,65536)
        files=None
        if x.assets_dir:
            d=Path(x.assets_dir); require(d.is_dir() and not d.is_symlink(),"HOLD_APPROVED_GDK_ASSET_BYTES_NOT_STAGED")
            entries=list(d.iterdir()); require({e.name for e in entries}==set(ASSETS),"CONFLICT_ASSET_BYTES_INVENTORY",True)
            files={e.name:load_bytes(e,20_000_000) for e in entries}
        pkg=None
        if x.msixvc2_artifact:
            q=Path(x.msixvc2_artifact); require(q.is_file() and not q.is_symlink(),"HOLD_GDK_MSIXVC2_ARTIFACT_BYTES_NOT_DOWNLOADED")
            pkg=file_digest(q)
        out=assess(p,ident,load_json(x.cas_receipt),load_json(x.version_approval),load_json(x.assets_manifest),files,
          load_json(x.sdk_capability),load_json(x.msixvc2_receipt),pkg,load_json(x.signing_receipt),
          load_json(x.revision_preflight),load_json(x.physical_gui_receipt))
    except (Hold,Conflict) as e:
        out={"schema":"signal-sprint-current-gdk-post-identity-preflight-v1",
          "status":"CONFLICT_PREFLIGHT_INPUT_INVALID" if isinstance(e,Conflict) else "HOLD_PREFLIGHT_INPUT_MISSING",
          "first_missing_condition":str(e),"ordinary_msix_allowed":False,"gdk_package_verified":False,
          "physical_gui_verified":False,"product_acceptance":False}
    Path(x.output).parent.mkdir(parents=True,exist_ok=True)
    Path(x.output).write_text(json.dumps(out,sort_keys=True,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"status":out["status"],"first_missing_condition":out.get("first_missing_condition"),
      "package_inputs_ready":out.get("package_inputs_ready",False)}))
    return 2 if out["status"].startswith("CONFLICT_") else 0

if __name__=="__main__": raise SystemExit(main())
