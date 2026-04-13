#!/usr/bin/env python3
"""
AutoRip Standalone — Windows CD ripper
Tourne en arrière-plan, icône dans la barre système.
"""
import shutil
import sys
import threading
import time
import logging
from pathlib import Path
from datetime import datetime

from autorip_win.config import Config
from autorip_win.state import AppState, RipState
from autorip_win.detector import wait_for_audio_cd
from autorip_win.mb_client import query_disc_auto, fetch_cover_art
from autorip_win.ripper import rip_and_encode_all
from autorip_win.tagger import tag_audio, build_track_relpath
from autorip_win.notifier import notify_success, notify_error, notify_unknown
from autorip_win.web import run_web
from autorip_win.tray import run_tray


def setup_logging(log_path: Path):
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[
            logging.FileHandler(log_path, encoding="utf-8"),
            logging.StreamHandler(sys.stdout),
        ],
    )


def rip_daemon(config: Config, state: AppState, stop_event: threading.Event):
    log = logging.getLogger("autorip.daemon")

    while not stop_event.is_set():
        try:
            state.set_state(RipState.DETECTING, "En attente d'un CD...")
            log.info("Waiting for CD...")

            drive, disc = wait_for_audio_cd(config.cd_device)
            total_tracks = len(disc.tracks)
            disc_id = disc.id
            log.info("CD detected: drive=%s disc_id=%s tracks=%d", drive, disc_id, total_tracks)

            state.set_state(RipState.QUERYING, f"Identification du disque ({total_tracks} pistes)...")
            release, is_known = query_disc_auto(disc_id, total_tracks, config.confidence_threshold)
            log.info("Release: %s — %s (known=%s, score=%d)", release.artist, release.title, is_known, release.score)

            work_dir = Path(config.app_dir()) / "work"
            work_dir.mkdir(parents=True, exist_ok=True)

            def progress_cb(track_num, total, phase):
                with state.lock:
                    state.current_track = track_num
                    state.total_tracks = total
                    state.progress = int(track_num / total * 75)
                    state.message = f"{'Rip' if phase == 'ripping' else 'Encodage'} piste {track_num}/{total} — {release.artist} · {release.title}"
                    state.rip_state = RipState.RIPPING if phase == "ripping" else RipState.ENCODING

            fmt = config.output_format
            audio_files = rip_and_encode_all(
                drive, work_dir, total_tracks,
                output_format=fmt, mp3_bitrate=config.mp3_bitrate,
                progress_cb=progress_cb,
            )

            if not any(f for f in audio_files if f is not None):
                raise RuntimeError(f"Aucun fichier {fmt.upper()} produit — erreur de lecture du CD")

            state.set_state(RipState.TAGGING, "Récupération de la pochette...", 78)
            cover_art = None
            if is_known and release.id not in ("unknown", "cdstub"):
                cover_art = fetch_cover_art(release.id)

            state.set_state(RipState.TAGGING, f"Tagging des fichiers {fmt.upper()}...", 82)
            dest_root = Path(config.output_known if is_known else config.output_unknown)
            file_pairs = []

            for i, audio_path in enumerate(audio_files):
                if audio_path is None:
                    continue
                tag_audio(audio_path, release, i, cover_art, fmt)
                rel = build_track_relpath(release, i, fmt)
                file_pairs.append((audio_path, rel))

            if cover_art and file_pairs:
                cover_path = work_dir / "cover.jpg"
                cover_path.write_bytes(cover_art)
                file_pairs.append((cover_path, file_pairs[0][1].parent / "cover.jpg"))

            state.set_state(RipState.COPYING, "Copie vers le dossier de destination...", 88)
            dest_root.mkdir(parents=True, exist_ok=True)
            for src, rel_dest in file_pairs:
                dest = dest_root / rel_dest
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dest)

            shutil.rmtree(work_dir, ignore_errors=True)

            track_count = len([f for f in audio_files if f is not None])
            with state.lock:
                state.history.insert(0, {
                    "artist": release.artist,
                    "album": release.title,
                    "year": release.year,
                    "tracks": track_count,
                    "format": fmt.upper(),
                    "dest": str(dest_root / build_track_relpath(release, 0, fmt).parent),
                    "ok": True,
                    "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M"),
                })

            state.set_state(RipState.DONE, f"Terminé : {release.artist} — {release.title}", 100)
            log.info("Done: %s — %s (%d tracks)", release.artist, release.title, track_count)

            if is_known:
                notify_success(release.artist, release.title, track_count)
            else:
                notify_unknown(disc_id)

            # Eject
            import subprocess
            subprocess.run(
                [
                    "powershell", "-Command",
                    f"(New-Object -ComObject Shell.Application).Namespace(17).ParseName('{drive}\\').InvokeVerb('Eject')"
                ],
                capture_output=True,
            )

            time.sleep(5)

        except Exception as e:
            log.exception("Error in rip daemon: %s", e)
            notify_error(str(e))
            with state.lock:
                state.rip_state = RipState.ERROR
                state.error = str(e)
                state.message = f"Erreur : {e}"
            shutil.rmtree(Path(config.app_dir()) / "work", ignore_errors=True)
            time.sleep(15)


def main():
    config = Config.load()
    state = AppState()
    stop_event = threading.Event()

    log_path = Path(config.app_dir()) / "autorip.log"
    setup_logging(log_path)
    log = logging.getLogger("autorip.main")
    log.info("AutoRip Standalone starting...")

    # Web server thread
    threading.Thread(
        target=run_web,
        args=(config, state, stop_event),
        daemon=True,
    ).start()

    # Rip daemon thread
    threading.Thread(
        target=rip_daemon,
        args=(config, state, stop_event),
        daemon=True,
    ).start()

    # Tray icon runs on main thread (required by Windows)
    run_tray(config.web_port, stop_event)
    log.info("AutoRip stopped.")


if __name__ == "__main__":
    main()
