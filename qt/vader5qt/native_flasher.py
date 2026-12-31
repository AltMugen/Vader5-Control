"""Known-file, explicit-stage planner for platform-pinned native Go flashers.

Only exact locally supplied approved kit files can enter automatic grouping.
No executable is run by this pure planner. Native CLI verifies each selected
image again offline and owns the final interactive confirmation/readback.
"""
from dataclasses import dataclass
import hashlib
import json
import zlib
from pathlib import Path
import platform
import re
import stat
import time

from .upstream_images import UPSTREAM_RELEASES

COMMIT="73922bff57edeef095b6f573e41f0edd676bb625"
PLATFORM_COMMIT={"linux":COMMIT,"win32":"6ec0da954cf9eba37ec2b84fc3d31283803e0de8"}
PINNED_BINARY={
    "linux":"8cd16e327a2ed4e1238635ab119729846dd49289ea14307c1b0a047d2a26458c",
    "win32":"986cf15d39ac70f2d62c0ad44849e15f85e25657945552eeb714ed18c2d6e3fa",
}
# Stock hashes from published F5 kit manifests and Go verifier; custom Main
# is the byte-identical verified local d99a60b build (retains 7.2.2.8 version).
# CRC values independently obtained from pinned Go's offline verify.
KNOWN={
 "3b81a4ad188da14afd97384dae24f5bbd1e1434468a850ec5555eaf1fa3c637d":("main","7.1.5.4",114188,"de8236fb","legacy"),
 "16f5c6e953fa14758bc337e9f61c5ecad75dd7a01918b7a72a66763d82a542db":("main","7.2.2.8",218504,"85ba5d46","current"),
 "ab0630bcb102f348538e31e5a4562149731108084ca531af5625c3f287776ae2":("main","7.2.2.8",148460,"1e90abb9","custom"),
 "2734821fdafb49104e68744fa5c194b97534af7812952dcdae9740e8b75a5c8b":("main","7.2.2.8",149892,"d8c4ada5","custom"),
 "bcfd943b4aa1c3f8f7fe631056f0e14483b287cab98eb49a0152bc00a2696c16":("rf","1.0.2.4",23364,"29fee9d3","legacy"),
 "b8dae900e58b69fc6b0329bba89041042520d7aaf27860d44ca42e08a14d3eec":("rf","1.0.4.8",27380,"24040e04","current"),
 "c2f07c30f02bb844fc76bfd64abda985cfec2e340920a2cc7dc04d4a5dcc3c3a":("dongle","0.4.6.7",22212,"0be371f1","legacy"),
 "3116de578957f4745b794a75a412ab9ef6d098e3da4d639889bedc4e9edd2519":("dongle","0.4.8.5",27028,"f595a2b1","current"),
 "b9463b4cd73bd364144fb98997816bb52f134b8da03df2115d47f106de910005":("si-target","3.5.1.8",355552,"b3d5028e","legacy"),
 "4634d9594dbea7ed1bd981a791489e8c4352279842f86e84f60c336662eccb53":("si-target","3.6.0.5",355104,"44c2d50f","current"),
 "7384429e33ee1f340fbffe46aa928a0099c163e1374a40f6f9f27468a6f16ddf":("loader","BR23",11264,"","loader"),
}
FACTORY_SI3605_HASH="4634d9594dbea7ed1bd981a791489e8c4352279842f86e84f60c336662eccb53"
FACTORY_SI3518_HASH="b9463b4cd73bd364144fb98997816bb52f134b8da03df2115d47f106de910005"

ROLE_ORDER=("main","rf","si-source","si-target","loader","dongle")
FRESH_SECONDS=120


class PlanError(ValueError):
    pass


def platform_supported(name,machine=None):
    return name in PINNED_BINARY and (machine or platform.machine()).lower() in ("amd64","x86_64")


def binary_pinned(binary,name):
    return bool(binary and platform_supported(name) and binary.get("sha256")==PINNED_BINARY[name])


@dataclass(frozen=True)
class FirmwareFile:
    role:str
    path:str
    name:str
    sha256:str
    size:int
    version:str
    crc:str
    family:str
    metadata_sha256:str=""
    source_commit:str=""

    def view(self):
        return {"role":self.role,"path":self.path,"name":self.name,"sha256":self.sha256,
                "size":self.size,"version":self.version,"verified":self.family!="custom-local","error":"",
                "family":self.family,"metadataDeclared":self.family=="custom-local"}


def _custom_metadata(p,data,digest):
    """Explicit local declaration, not a signature or firmware version proof."""
    sidecar=p.with_name(p.name+".json")
    try:
        if not sidecar.is_file() or sidecar.stat().st_size>16384:
            raise PlanError("Unknown image hash; supply a bounded adjacent <image>.json metadata manifest or choose an approved kit")
        raw=sidecar.read_bytes()
        meta=json.loads(raw)
    except (OSError,ValueError) as error:
        raise PlanError(f"Unknown/custom image metadata unavailable or malformed: {error}") from error
    keys={"schema","model","target","version","sha256","size","source_commit"}
    versions={"main":"7.2.2.8","rf":"1.0.4.8","dongle":"0.4.8.5"}
    if (not isinstance(meta,dict) or set(meta)!=keys or meta["schema"]!="vader5-native-image-v1"
            or meta["model"]!="Flydigi Vader 5 Pro" or not isinstance(meta["target"],str)
            or meta["target"] not in versions or meta["version"]!=versions[meta["target"]]
            or meta["sha256"]!=digest or type(meta["size"]) is not int or meta["size"]!=len(data)
            or not isinstance(meta["source_commit"],str) or not re.fullmatch(r"[0-9a-f]{40}",meta["source_commit"])):
        raise PlanError("Custom image requires exact F5 model, supported version, target, SHA-256, size and source commit")
    role=meta["target"]
    for commit,pins in UPSTREAM_RELEASES.values():
        pin=pins["F5-Main.bin"]
        if digest==pin[0] and (meta["source_commit"]!=commit or role!="main"):
            raise PlanError("Incorrect provenance for reviewed upstream Main")
    # CRC only identifies chosen bytes; Go verify independently checks actual
    # F5 image descriptors, vector/loader or Telink geometry and CRC before write.
    if role=="main":
        if len(data)<8 or len(data)>0x3b000 or len(data)%2:
            raise PlanError("Custom Main image size outside F5 limits")
        crc=0xffffffff
        for b in data:
            crc^=b<<24
            for _ in range(8):
                crc=((crc<<1)^ (0x04c11db7 if crc&0x80000000 else 0))&0xffffffff
    else:
        if len(data)<36 or len(data)>(0xa000 if role=="rf" else 0xf000):
            raise PlanError("Custom Telink image size outside F5 limits")
        crc=(~zlib.crc32(data[:-4]))&0xffffffff
        if crc!=int.from_bytes(data[-4:],"little"):
            raise PlanError("Custom Telink image CRC mismatch")
    return FirmwareFile(role,str(p),p.name,digest,len(data),meta["version"],f"{crc:08x}",
                        "custom-local",hashlib.sha256(raw).hexdigest(),meta["source_commit"])


def classify_file(path):
    if not isinstance(path,str) or not path or "\0" in path:
        raise PlanError("Invalid local firmware path")
    try:
        p=Path(path).expanduser().resolve(strict=True)
        s=p.stat()
        if not stat.S_ISREG(s.st_mode) or not 1<=s.st_size<=1024*1024:
            raise PlanError("Expected bounded regular local firmware file")
        with p.open("rb") as stream:
            data=stream.read(1024*1024+1)
        if len(data)!=s.st_size:
            raise PlanError("Firmware file changed during classification")
    except OSError as error:
        raise PlanError(f"Firmware file unavailable: {error}") from error
    digest=hashlib.sha256(data).hexdigest()
    entry=KNOWN.get(digest)
    if entry is None:
        return _custom_metadata(p,data,digest)
    role,version,size,crc,family=entry
    if len(data)!=size:
        raise PlanError("Recognized artifact size mismatch")
    return FirmwareFile(role,str(p),p.name,digest,size,version,crc,family)


def classify_compatible_reference(path):
    f=classify_file(path)
    if f.sha256!=FACTORY_SI3605_HASH or f.role!='si-target' or f.version!='3.6.0.5' or f.family!='current':
        raise PlanError("Compatible SI source must be the exact factory SI 3.6.0.5 UFW")
    return f


def group_files(old,paths):
    """Atomic selection; duplicates, mixed kit or unknown images refuse group."""
    if len(paths)>len(ROLE_ORDER):
        raise PlanError("Too many firmware files")
    files=dict(old)
    for path in paths:
        f=classify_file(path)
        if f.role in files:
            if f==files[f.role]:
                continue
            raise PlanError(f"Duplicate firmware role: {f.role}")
        files[f.role]=f
    # Old SI source is intentionally permitted alongside current targets.
    families={f.family for f in files.values() if f.family not in ("source","loader")}
    if "legacy" in families and families-{"legacy"}:
        raise PlanError("Mixed 7.1/7.2 firmware kits; choose images for one direction only")
    # Preserve the reviewed image family across repeated manual additions
    # and UAC resume. Factory SI and the loader are independent prerequisites.
    origins=set()
    for f in files.values():
        if f.role not in ("main","rf","dongle"):
            continue
        if f.family in ("legacy","current"):
            origins.add("stock")
            continue
        origin="custom"
        for tag,(commit,pins) in UPSTREAM_RELEASES.items():
            if f.source_commit==commit:
                if (f.sha256,f.size,f.role,f.version) not in pins.values():
                    raise PlanError("Image does not match the declared upstream release")
                origin=tag
        origins.add(origin)
    if len(origins)>1:
        raise PlanError("Mixed firmware sources or releases; select one controller and receiver kit")
    return files


def verify_files(files):
    for f in files.values():
        if classify_file(f.path)!=f:
            raise PlanError("Selected artifact changed; reselect files")


@dataclass(frozen=True)
class Identity:
    location:str
    kind:str
    main:str
    si:str
    version:str
    crc:str

    def key(self):
        return (self.kind,self.location,self.main,self.si,self.version,self.crc)


IDENTITY_RE=re.compile(r"^Vader 5 Pro F5 at ([^\r\n]+)\s*\n"
                       r"Main ([0-9]\.[0-9]\.[0-9]\.[0-9]), SI ([0-9]\.[0-9]\.[0-9]\.[0-9]), "
                       r"(rf|dongle) ([0-9]\.[0-9]\.[0-9]\.[0-9]), active CRC ([0-9a-f]{8})\s*$",
                       re.M)


def parse_inspect(output):
    matches=IDENTITY_RE.findall(output)
    if len(matches)!=1:
        raise PlanError("CLI did not return one verified F5 identity/version/CRC record")
    location,main,si,kind,version,crc=matches[0]
    return Identity(location.strip(),kind,main,si,version,crc)


def parse_verify(output,f):
    """Check exact CLI output; success exit status alone is not sufficient."""
    expected_role="si" if f.role.startswith("si-") else f.role
    header=f"Image: {expected_role}, {f.size} bytes, CRC {f.crc}"
    lines=output.splitlines()
    images=[line for line in lines if line.startswith("Image:")]
    digests=[line for line in lines if line.startswith("SHA-256:")]
    if expected_role=="si":
        header+=f", factory SI {f.version} (flash payload CRC)"
    pattern=re.escape(header)
    if expected_role in ("rf","dongle"):
        pattern+=r", [1-9][0-9]* HID reports"
    if len(images)!=1 or not re.fullmatch(pattern,images[0]) or digests!=[f"SHA-256: {f.sha256}"]:
        raise PlanError("Offline CLI verification does not match chosen artifact")


def parse_dry_run(output,f,*,compatible=False):
    """Require the explicit no-write result, including both ends of a transition."""
    parse_verify(output,f)
    identity=parse_inspect(output)
    if f.role=="main":
        expected=f"Dry run: would replace Main {identity.main} with the image, CRC {f.crc}. No update requested."
    elif f.role=="si-target":
        expected=f"Dry run: SI {identity.si} -> {f.version}; no update mode entered, no flash written."
    else:
        expected=f"Dry run: would update {f.role}, CRC {identity.crc} -> {f.crc}. No update requested."
    lines=output.splitlines()
    if ([line for line in lines if line.startswith("Dry run:")]!=[expected]
            or lines[-1]!=expected or identity.kind!=("dongle" if f.role=="dongle" else "rf")
            or compatible!=("Compatible lighting source: exact stock reference validated;" in output)):
        raise PlanError("CLI dry run did not confirm the requested transition")
    return identity


def confirmed_return(output,chip,f,old):
    """Exit zero and a new inspect alone cannot prove that Main was written."""
    lines=output.splitlines()
    if chip=="main":
        return ("Main image written and verified in the spare slot. Waiting for the restart..." in lines
                and f"Controller returned with Main {f.version} (was {old.main})." in lines)
    if chip in ("rf","dongle"):
        return (f"Verified {chip} {f.version} after restart, active CRC {f.crc}" in lines)
    if chip!="si" or "SI_PREWRITE_RETURN_" in output:
        return False
    unchanged=(f"Original controller returned at {old.location}: Main {old.main}, SI {old.si}, "
               f"RF {old.version}, CRC {old.crc} unchanged.")
    unchanged_v5=(f"The controller is back at {old.location} unchanged: Main {old.main}, SI {old.si}, "
                  f"RF {old.version}, CRC {old.crc}.")
    if "SI_NOOP_RETURN_VERIFIED backup_saved=true" in lines:
        return (old.si==f.version and (unchanged in lines or unchanged_v5 in lines)
                and not any(marker in output for marker in
                            ("Starting native Go SI update", "Writing SI. Do not disconnect or interrupt.",
                             "written and verified")))
    returned=(unchanged if old.si==f.version else
              f"Controller returned at same port, same board, Main {old.main}, SI {f.version}, RF {old.version}.")
    returned_v5=(unchanged_v5 if old.si==f.version else
                 f"The controller is back: Main {old.main}, SI {f.version}, RF {old.version}.")
    old_proof=f"Native SI {f.version} written and verified byte-for-byte; preserved all bytes outside the stock firmware range. Restart and verify reported SI version."
    new_proof=f"SI {f.version} written and verified byte for byte. The rest of the flash is unchanged."
    return ((returned in lines and old_proof in lines) or
            (returned_v5 in lines and new_proof in lines))



def _stage(chip,current,target,status,path="",required=True,reason=""):
    return {"chip":chip,"current":current or "—","target":target or "—","status":status,
            "path":path,"required":required,"reason":reason}


def _version(v):
    return tuple(int(k) for k in v.split("."))


def _rollback_plan(files,identity,completed):
    """Main 7154 first, then exact stock SI 3518. Never downgrade RF/receiver."""
    stages=[];missing=[]
    warnings=["RF and receiver stay unchanged during rollback. Profile settings are not automatically restored."]
    main=files.get("main");si=files.get("si-target")
    requested=set(files)&{"main","rf","si-target","dongle"}
    if requested-{"main","si-target"} or (main and (main.version!="7.1.5.4" or main.family!="legacy")) or (si and (si.version!="3.5.1.8" or si.family!="legacy")):
        return [_stage("main","","7.1.5.4","blocked",reason="Rollback supports only exact Main 7.1.5.4 and SI 3.5.1.8; RF and receiver downgrade refused")],missing,warnings
    if identity is None or identity.kind!="rf":
        for chip,f in (("main",main),("si",si)):
            if f: stages.append(_stage(chip,"",f.version,"pending" if identity is None else "reconnect",f.path,reason="Inspect the connected device first" if identity is None else "Connect controller by USB cable; unplug receiver first"))
        return stages,missing,warnings
    if main:
        done=completed.get("main")== (main.sha256,identity.location,"done") and identity.main==main.version
        status="blocked" if identity.main not in ("7.1.5.4","7.2.2.8") else "done" if done else "ready"
        reason="Unsupported Main transition" if status=="blocked" else "Native CLI verified spare slot and restart; Main has no active CRC readback" if done else "Same Main version does not prove same binary; explicit flash required"
        stages.append(_stage("main",identity.main,main.version,status,main.path,reason=reason))
        if not si:
            warnings.append("Main rollback does not roll back SI, RF, receiver or settings.")
    if si:
        if identity.si=="3.5.1.8" and identity.main!="7.1.5.4":
            status="pending" if main and identity.main=="7.2.2.8" else "blocked"
            reason="Main 7.2.2.8 with legacy SI is incompatible; restore verified factory Main 7.1.5.4 before considering this legacy combination complete"
        elif identity.si=="3.5.1.8":
            done=completed.get("si")== (si.sha256,identity.location,"done")
            status="done" if done else "matched"
            reason="Native SI payload/backup verified by CLI; fresh reported version confirmed" if done else "Reported SI version meets requirement; not byte-verified"
        elif identity.si!="3.6.0.5" or identity.version!="1.0.4.8" or identity.main not in ("7.1.5.4","7.2.2.8"):
            status="blocked";reason="SI rollback requires exact source SI 3.6.0.5 and RF 1.0.4.8"
        elif identity.main!="7.1.5.4" and not main:
            missing.append("main");status="missing";reason="Select factory Main 7.1.5.4 before rolling back SI"
        elif "loader" not in files:
            missing.append("loader");status="missing";reason="Prepare the verified SI service loader"
        elif identity.main!="7.1.5.4" or (main and stages[0]["status"]!="done"):
            status="pending";reason="Complete Main 7.1.5.4 rollback before SI"
        else:
            status="ready";reason="SI rollback requires full backup before write"
        stages.append(_stage("si",identity.si,si.version,status,si.path,reason=reason))
        warnings.append("SI 3.6.0.5 to 3.5.1.8: keep power and USB stable.")
        warnings.append("SI: isolated USB bus on Linux; Windows hardware not yet tested. No automatic retry.")
    return stages,missing,warnings


def make_plan(files,identity=None,completed=None,*,compatible_restore=False):
    """Plan next single component without choosing ports or inventing versions."""
    completed=completed or {}
    stages=[];warnings=[];missing=[]
    requested=set(files)&{"main","rf","si-target","dongle"}
    if not requested:
        return stages,missing,warnings
    if any(f.family=="custom-local" for f in files.values()):
        warnings.append("Custom image version is locally declared, not authenticated by CLI; native Go must verify target and image before any dry run.")
    legacy=any(f.family=="legacy" for f in files.values())
    if legacy:
        return _rollback_plan(files,identity,completed)
    if identity is None:
        for chip in ("rf","si","main","dongle"):
            role="si-target" if chip=="si" else chip
            if role in files:
                f=files[role];stages.append(_stage(chip,"",f.version,"pending",f.path,reason="Inspect the connected device first"))
        return stages,missing,warnings
    if identity.main=="7.2.2.8" and identity.si in ("3.5.1.7","3.5.1.8"):
        si=files.get("si-target")
        return [_stage("si",identity.si,"3.6.0.5","blocked",si.path if si else "",
                       reason="Main 7.2.2.8 with legacy SI is incompatible; restore verified factory Main 7.1.5.4 before considering this legacy combination complete")],missing,warnings
    wired=identity.kind=="rf"
    any_wired=bool(requested&{"main","rf","si-target"})
    # When all explicitly requested wired stages were terminal-verified,
    # receiver can be inspected separately. Before then avoid cross-attachment guesses.
    if not wired and any_wired:
        outstanding=[chip for chip in ("rf","si","main") if
                     ("si-target" if chip=="si" else chip) in files and chip not in completed]
        if outstanding:
            return [_stage(chip,"",files["si-target" if chip=="si" else chip].version,"reconnect",
                           files["si-target" if chip=="si" else chip].path,
                           reason="Connect controller by USB cable; unplug receiver first") for chip in outstanding],missing,warnings
    if wired:
        main_target=files.get("main")
        to_current=bool(main_target and main_target.family!="legacy")
        want_si=("si-target" in files or (to_current and _version(identity.si)<_version("3.6.0.5")))
        need_rf=("rf" in files or (to_current and _version(identity.version)<_version("1.0.4.8")) or
                 (want_si and identity.si in ("3.5.1.7","3.5.1.8") and identity.version!="1.0.4.8"))
        if need_rf:
            f=files.get("rf")
            if f is None:
                missing.append("rf");stages.append(_stage("rf",identity.version,"1.0.4.8","missing",
                    reason="RF 1.0.4.8 is required before SI/Main"))
            elif _version(identity.version)>_version(f.version):
                stages.append(_stage("rf",identity.version,f.version,"blocked",f.path,reason="Automatic RF downgrade refused"))
            elif identity.version==f.version and identity.crc==f.crc:
                stages.append(_stage("rf",identity.version,f.version,"matched",f.path,reason="Fresh installed RF CRC matches selected image"))
            else:
                stages.append(_stage("rf",identity.version,f.version,"ready",f.path,reason="Update RF first; exact active CRC readback required"))
        if want_si:
            f=files.get("si-target")
            if _version(identity.si)>=_version("3.6.0.5"):
                if identity.si=="3.6.0.5":
                    done=bool(f and completed.get("si")== (f.sha256,identity.location,"done"))
                    if (compatible_restore and not done and f and f.sha256==FACTORY_SI3605_HASH and
                            identity.main=="7.1.5.4" and identity.version=="1.0.4.8"):
                        if "loader" not in files:
                            missing.append("loader")
                            stages.append(_stage("si",identity.si,"3.6.0.5","missing",f.path,reason="Prepare the verified SI service loader"))
                        else:
                            stages.append(_stage("si",identity.si,"3.6.0.5","ready",f.path,reason="Explicit factory SI restoration; exact source validation and full backup required"))
                    else:
                        stages.append(_stage("si",identity.si,"3.6.0.5","done" if done else "matched",f.path if f else "",
                            reason=("Native SI payload/backup verified by CLI; fresh reported version confirmed" if done else
                                    "Reported SI version meets requirement; not byte-verified")))
                else:
                    stages.append(_stage("si",identity.si,"3.6.0.5","blocked",f.path if f else "",reason="Automatic SI downgrade refused"))
            else:
                absent=["si-target"] if f is None else (["loader"] if "loader" not in files else [])
                missing.extend(absent)
                if identity.main!="7.1.5.4" or identity.si not in ("3.5.1.7","3.5.1.8") or _version(identity.version)>_version("1.0.4.8"):
                    stages.append(_stage("si",identity.si,"3.6.0.5","blocked",f.path if f else "",
                        reason="SI reported an invalid version; do not write until normal communication is restored" if identity.si=="0.0.0.1" else "Native SI only supports Main 7.1.5.4, SI 3.5.1.7/3.5.1.8, RF exactly 1.0.4.8"))
                elif absent:
                    stages.append(_stage("si",identity.si,"3.6.0.5","missing",f.path if f else "",
                        reason="Select target SI 3.6.0.5" if f is None else "Prepare the verified SI service loader"))
                elif identity.version!="1.0.4.8":
                    stages.append(_stage("si",identity.si,"3.6.0.5","pending",f.path,
                        reason="Complete exact RF 1.0.4.8 before SI"))
                else:
                    stages.append(_stage("si",identity.si,"3.6.0.5","ready",f.path,
                        reason="Native SI experimental; source backup and root/admin required"))
                    warnings.append("SI: isolated USB bus on Linux; Windows hardware not yet tested. No automatic retry.")
                    if identity.si=="3.5.1.7":
                        warnings.append("SI 3.5.1.7: exact known physical source only; native upgrade tested offline. Unknown sources are backed up and refused before writing.")
        if main_target:
            if identity.main not in ("7.1.5.4","7.2.2.8"):
                stages.append(_stage("main",identity.main,main_target.version,"blocked",main_target.path,reason="Unsupported Main transition"))
            elif to_current and (_version(identity.si)<_version("3.6.0.5") or _version(identity.version)<_version("1.0.4.8")):
                stages.append(_stage("main",identity.main,main_target.version,"pending",main_target.path,reason="Finish RF and compatible SI first"))
            elif completed.get("main")== (main_target.sha256,identity.location,"done") and identity.main==main_target.version:
                stages.append(_stage("main",identity.main,main_target.version,"done",main_target.path,
                    reason="Native CLI verified spare slot and restart; Main has no active CRC readback"))
            else:
                stages.append(_stage("main",identity.main,main_target.version,"ready",main_target.path,
                    reason="Same Main version does not prove same binary; explicit flash required"))
    if "dongle" in files:
        f=files["dongle"]
        if wired:
            stages.append(_stage("dongle","",f.version,"reconnect",f.path,reason="After controller stages, unplug cable and inspect paired receiver"))
        elif identity.main!="7.2.2.8" or _version(identity.si)<_version("3.6.0.5"):
            stages.append(_stage("dongle",identity.version,f.version,"blocked",f.path,reason="Current receiver requires paired compatible Main/SI"))
        elif _version(identity.version)>_version(f.version):
            stages.append(_stage("dongle",identity.version,f.version,"blocked",f.path,reason="Automatic receiver downgrade refused"))
        elif identity.version==f.version and identity.crc==f.crc:
            stages.append(_stage("dongle",identity.version,f.version,"matched",f.path,reason="Fresh installed receiver CRC matches selected image"))
        else:
            stages.append(_stage("dongle",identity.version,f.version,"ready",f.path,
                                 reason="Keep controller awake and paired; exact receiver CRC readback required"))
    return stages,list(dict.fromkeys(missing)),warnings


def bundled_binary_path(name):
    suffix=".exe" if name.startswith("win") else ""
    return Path(__file__).resolve().parents[1]/"native-flasher"/("flydigi-vader-5-pro-flasher-"+PLATFORM_COMMIT[name][:7]+suffix)


def next_stage(stages):
    for stage in stages:
        if stage["status"] in ("matched","done"):
            continue
        return stage if stage["status"]=="ready" else None
    return None


def verify_args(f):
    return ["verify","si" if f.role.startswith("si-") else f.role,f.path]


def dry_args(chip,f,compatible_source=None):
    args=["flash","--dry-run"]
    if compatible_source is not None:
        if chip!="si" or compatible_source.sha256!=FACTORY_SI3605_HASH or f.sha256 not in (FACTORY_SI3518_HASH,FACTORY_SI3605_HASH):
            raise PlanError("Compatible SI source/target must be the exact factory images")
        args += ["--compatible-lighting-source","--source",compatible_source.path]
    return args+[chip,f.path]


def flash_args(chip,f,files,backup=None,compatible_source=None):
    if chip=="si":
        if not backup:
            raise PlanError("New private SI backup destination required")
        p=Path(backup)
        if p.exists() or p.is_symlink():
            raise PlanError("SI backup destination must not exist")
        args=["flash","--loader",files["loader"].path,"--backup",str(p)]
        if compatible_source is not None:
            if compatible_source.sha256!=FACTORY_SI3605_HASH or f.sha256 not in (FACTORY_SI3518_HASH,FACTORY_SI3605_HASH):
                raise PlanError("Compatible SI source/target must be the exact factory images")
            args += ["--compatible-lighting-source","--source",compatible_source.path]
        return args+["si",f.path]
    return ["flash",chip,f.path]


def stage_command_files(binary,chip,files,directory,compatible_source=None):
    """Private immutable copies for the explicit terminal launch.

    Exact bytes rehashed after copy, closing accidental rebuild/race windows
    between preflight and native CLI opening the file. No write to device.
    Backup path is deliberately outside this disposable directory.
    """
    import os
    from dataclasses import replace
    directory=Path(directory)

    def copy_checked(source,destination,sha,size,executable=False):
        digest=hashlib.sha256();length=0
        fd=os.open(destination,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,"wb") as out,open(source,"rb") as stream:
            for chunk in iter(lambda:stream.read(1024*1024),b""):
                length+=len(chunk)
                if length>size:
                    raise PlanError("Artifact changed while preparing terminal")
                digest.update(chunk);out.write(chunk)
            out.flush();os.fsync(out.fileno())
        if digest.hexdigest()!=sha or length!=size:
            raise PlanError("Artifact changed while preparing terminal")
        destination.chmod(0o500 if executable else 0o400)
        return str(destination)

    executable=copy_checked(binary["path"],directory/Path(binary["path"]).name,
                            binary["sha256"],binary["size"],True)
    roles=("si-target","loader") if chip=="si" else ("loader",) if chip=="si-backup" else (chip,)
    staged={}
    for role in roles:
        f=files[role];suffix=".ufw" if role.startswith("si-") else ".bin"
        path=copy_checked(f.path,directory/(role+suffix),f.sha256,f.size)
        staged[role]=replace(f,path=path)
    if compatible_source is not None:
        if chip!="si" or classify_compatible_reference(compatible_source.path)!=compatible_source:
            raise PlanError("Compatible SI source changed before terminal")
        f=compatible_source
        path=copy_checked(f.path,directory/"si-factory-reference.ufw",f.sha256,f.size)
        staged["si-factory-reference"]=replace(f,path=path)
    return executable,staged

# The publicly hosted loader is not included in the application or firmware.
# A user may import the verified file or fetch the exact pinned revision once.
LOADER_HASH="7384429e33ee1f340fbffe46aa928a0099c163e1374a40f6f9f27468a6f16ddf"
LOADER_SIZE=11264
LOADER_URL="https://raw.githubusercontent.com/kagaimiq/jl-uboot-tool/adb3f18889e88ac512ce0a3c4d8cc3d3cb30696a/data/loaderblobs/usb/br23loader.bin"

def cache_loader(data, directory):
    import os
    import tempfile
    if len(data)!=LOADER_SIZE or hashlib.sha256(data).hexdigest()!=LOADER_HASH:
        raise PlanError("SI service loader integrity check failed")
    directory=Path(directory)
    directory.mkdir(mode=0o700,parents=True,exist_ok=True)
    destination=directory/"br23loader.bin"
    fd,tmp=tempfile.mkstemp(prefix=".loader-",dir=directory)
    try:
        with os.fdopen(fd,"wb") as stream:
            stream.write(data);stream.flush();os.fsync(stream.fileno())
        os.replace(tmp,destination)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)
    return classify_file(str(destination))

def cached_loader(directory):
    try:
        item=classify_file(str(Path(directory)/"br23loader.bin"))
        return item if item.role=="loader" else None
    except PlanError:
        return None

def download_loader(directory, *, cancel=None, progress=lambda *_:None):
    """Explicit pinned loader retrieval, bounded transient retries only.

    No retry on integrity, redirect, size or TLS trust failure. Cancellation
    prevents the loader from entering the plan, even if a socket returns late.
    """
    import threading
    from urllib.request import build_opener, HTTPRedirectHandler, Request
    from .network_retry import _transient_network, RETRY_DELAYS
    cancel=cancel or threading.Event()
    class NoRedirect(HTTPRedirectHandler):
        def redirect_request(self,*args,**kwargs):
            raise PlanError('Unexpected SI loader redirect')
    total=len(RETRY_DELAYS)+1
    for i in range(total):
        if cancel.is_set():raise PlanError('SI loader download cancelled')
        try:
            opener=build_opener(NoRedirect())
            with opener.open(Request(LOADER_URL,headers={'User-Agent':'Vader5-Control-SI-Loader/1'}),timeout=10) as response:
                n=response.headers.get('Content-Length')
                if n is not None and (not n.isdecimal() or int(n)!=LOADER_SIZE):raise PlanError('Unexpected SI loader size')
                data=response.read(LOADER_SIZE+1)
        except Exception as error:
            if cancel.is_set():raise PlanError('SI loader download cancelled') from error
            if i==total-1 or not _transient_network(error):raise
            progress(i+2,total)
            if cancel.wait(RETRY_DELAYS[i]):raise PlanError('SI loader download cancelled')
            continue
        if cancel.is_set():raise PlanError('SI loader download cancelled')
        # Hash/size validation is outside the retry loop: a mismatch is terminal.
        return cache_loader(data,directory)
