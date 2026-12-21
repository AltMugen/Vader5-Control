"""Main-only downgrade. Keep the known working SI and RF pair intact."""
from hashlib import sha256
from pathlib import Path
import subprocess

from . import constants as c, planner

DIGEST = "3b81a4ad188da14afd97384dae24f5bbd1e1434468a850ec5555eaf1fa3c637d"


def compatible(info, legacy=False):
    return (info.is_vader5 and info.cable and info.gpa6 != legacy
            and info.main == (c.MAIN_LEGACY if legacy else c.MAIN_TARGET)
            and info.si == c.SI_TARGET and info.rf == c.RF_TARGET)


def run(platform, binary, image, *, dry_run=True, runner=subprocess.run):
    binary = Path(binary).resolve(strict=True)
    image = Path(image).resolve(strict=True)
    if not binary.is_file() or binary.suffix.lower() in (".cmd", ".bat"):
        raise ValueError("Select a trusted native F5 flasher executable")

    def check():
        if sha256(image.read_bytes()).hexdigest() != DIGEST:
            raise ValueError("Expected the pinned official F5 Main 7.1.5.4 image")
        with platform.open_controller() as ctrl:
            if not compatible(ctrl.info):
                raise planner.PlanError("Requires wired F5 7.2.2.8 + SI 3.6.0.5 + RF 1.0.4.8")

    check()
    runner([str(binary), "verify", "main", str(image)], check=True)
    runner([str(binary), "flash", "--dry-run", "main", str(image)], check=True)
    if dry_run:
        return None
    check()
    # The flasher performs its own identity checks and interactive confirmation.
    # Do not retry on a timeout or partial update.
    runner([str(binary), "flash", "main", str(image)], check=True)
    result = platform.wait_controller_info(timeout=45,
        predicate=lambda info: compatible(info, True))
    if not compatible(result, True):
        raise planner.PlanError("Main rollback verification failed")
    return result
