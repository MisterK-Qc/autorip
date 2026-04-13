import subprocess
import shutil
import logging
from pathlib import Path

from .config import cfg, MOUNT_KNOWN, MOUNT_UNKNOWN

log = logging.getLogger(__name__)


def ensure_mounted(share: str, mount_point: str) -> bool:
    mp = Path(mount_point)
    mp.mkdir(parents=True, exist_ok=True)

    result = subprocess.run(["mountpoint", "-q", mount_point])
    if result.returncode == 0:
        return True

    cmd = ["mount", "-t", "cifs", share, mount_point, "-o", cfg.smb_opts]
    result = subprocess.run(cmd, capture_output=True)
    if result.returncode != 0:
        log.error("Mount failed for %s: %s", share, result.stderr.decode(errors="replace"))
        return False

    log.info("Mounted %s → %s", share, mount_point)
    return True


def copy_to_nas(file_pairs: list[tuple[Path, Path]], known: bool) -> bool:
    """Copy (src_path, rel_dest_path) pairs to the appropriate NAS share."""
    share = cfg.nas_known if known else cfg.nas_unknown
    mount = MOUNT_KNOWN if known else MOUNT_UNKNOWN

    if not ensure_mounted(share, mount):
        return False

    mount_path = Path(mount)
    success = True

    for src, rel_dest in file_pairs:
        dest = mount_path / rel_dest
        dest.parent.mkdir(parents=True, exist_ok=True)
        try:
            shutil.copy2(src, dest)
            log.info("Copied %s → %s", src.name, dest)
        except Exception as e:
            log.error("Copy failed for %s: %s", src, e)
            success = False

    return success
