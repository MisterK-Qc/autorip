import subprocess
import logging
from pathlib import Path
from typing import Optional, Callable

log = logging.getLogger(__name__)


def rip_track(device: str, track_num: int, output_wav: Path) -> bool:
    """Rip a single track to WAV using cdparanoia."""
    cmd = [
        "cdparanoia",
        "--abort-on-skip",
        "-d", device,
        "--",
        str(track_num),
        str(output_wav),
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, timeout=600)
        if result.returncode != 0:
            log.error("cdparanoia failed for track %d: %s", track_num, result.stderr.decode(errors="replace"))
            return False
        return output_wav.exists() and output_wav.stat().st_size > 0
    except subprocess.TimeoutExpired:
        log.error("cdparanoia timed out on track %d", track_num)
        return False
    except Exception as e:
        log.error("Error ripping track %d: %s", track_num, e)
        return False


def encode_to_flac(wav_path: Path, flac_path: Path) -> bool:
    cmd = ["flac", "--silent", "--compression-level-8", "-o", str(flac_path), str(wav_path)]
    try:
        result = subprocess.run(cmd, capture_output=True, timeout=300)
        if result.returncode != 0:
            log.error("flac encoding failed: %s", result.stderr.decode(errors="replace"))
            return False
        return flac_path.exists()
    except Exception as e:
        log.error("Error encoding %s: %s", wav_path, e)
        return False


def encode_to_mp3(wav_path: Path, mp3_path: Path, bitrate: int) -> bool:
    cmd = ["lame", "-b", str(bitrate), "--silent", str(wav_path), str(mp3_path)]
    try:
        result = subprocess.run(cmd, capture_output=True, timeout=300)
        if result.returncode != 0:
            log.error("lame encoding failed: %s", result.stderr.decode(errors="replace"))
            return False
        return mp3_path.exists()
    except Exception as e:
        log.error("Error encoding %s: %s", wav_path, e)
        return False


def rip_and_encode_all(
    device: str,
    work_dir: Path,
    total_tracks: int,
    progress_cb: Optional[Callable] = None,
    fmt: str = "flac",
    mp3_bitrate: int = 320,
    cancel_event=None,
) -> list[Optional[Path]]:
    """Rip all tracks and encode to the requested format. Returns list of output paths (None on failure)."""
    work_dir.mkdir(parents=True, exist_ok=True)
    output_files = []

    for i in range(1, total_tracks + 1):
        if cancel_event and cancel_event.is_set():
            log.info("Rip cancelled before track %d", i)
            break
        wav_path = work_dir / f"track{i:02d}.wav"
        out_path = work_dir / f"track{i:02d}.{fmt}"

        if progress_cb:
            progress_cb(i, total_tracks, "ripping")
        log.info("Ripping track %d/%d...", i, total_tracks)

        if not rip_track(device, i, wav_path):
            log.error("Failed to rip track %d", i)
            output_files.append(None)
            continue

        if fmt == "wav":
            wav_path.rename(out_path)
            output_files.append(out_path if out_path.exists() else None)
            continue

        if progress_cb:
            progress_cb(i, total_tracks, "encoding")
        log.info("Encoding track %d/%d to %s...", i, total_tracks, fmt.upper())

        if fmt == "mp3":
            ok = encode_to_mp3(wav_path, out_path, mp3_bitrate)
        else:
            ok = encode_to_flac(wav_path, out_path)

        wav_path.unlink(missing_ok=True)
        output_files.append(out_path if ok else None)

    return output_files
