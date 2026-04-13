#!/usr/bin/env python3
import shutil
import threading
import logging
import time
from pathlib import Path

import discid

from autorip.config import (
    cfg, WORK_DIR, POLL_INTERVAL, POST_RIP_DELAY,
    LOG_FILE, WEB_HOST,
)
from autorip.state import AppState, RipState, Release
from autorip.mb_client import query_disc, fetch_cover_art
from autorip.ripper import rip_and_encode_all
from autorip.tagger import tag_file, build_track_relpath
from autorip.nas import copy_to_nas
from autorip.web import run_web

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE),
        logging.StreamHandler(),
    ],
)
log = logging.getLogger("autorip.main")


def wait_for_cd(device: str) -> discid.Disc:
    """Block until a readable CD is present. Returns discid.Disc."""
    while True:
        try:
            disc = discid.read(device)
            log.info("CD detected: disc_id=%s tracks=%d", disc.id, len(disc.tracks))
            return disc
        except discid.DiscError:
            time.sleep(POLL_INTERVAL)


def eject(device: str):
    import subprocess
    subprocess.run(["eject", device], capture_output=True)


def process_cd(state: AppState):
    work_dir = Path(WORK_DIR)

    # Reset cancel event for this cycle
    state.cancel_event.clear()

    # 1. Wait for CD
    state.set_state(RipState.DETECTING, "En attente d'un CD...")
    disc = wait_for_cd(cfg.cd_device)
    total_tracks = len(disc.tracks)
    disc_id = disc.id

    with state.lock:
        state.disc_track_count = total_tracks

    # 2. Query MusicBrainz
    state.set_state(RipState.QUERYING, f"Recherche MusicBrainz... ({total_tracks} piste{'s' if total_tracks > 1 else ''} détectée{'s' if total_tracks > 1 else ''})")
    releases, is_confident = query_disc(disc_id, total_tracks)

    chosen: Release
    is_known: bool

    if not releases:
        # No match — ask user to enter info manually
        log.info("No MusicBrainz match — waiting for manual entry")
        with state.lock:
            state.rip_state = RipState.WAITING_MANUAL
            state.message = f"Album non trouvé dans MusicBrainz — entrez les informations ou continuez sans métadonnées"
            state.disc_track_count = total_tracks
            state.choice_event.clear()

        state.choice_event.wait()

        with state.lock:
            chosen = state.chosen_release
        if chosen is None:
            # User chose to rip without metadata
            is_known = False
            chosen = Release(
                id="unknown",
                title=f"Unknown Album [{disc_id[:8]}]",
                artist="Unknown Artist",
                year="",
                tracks=[{"number": str(i), "title": f"Track {i:02d}", "length": 0}
                        for i in range(1, total_tracks + 1)],
                score=0,
            )
        else:
            is_known = True
            log.info("Manual entry: %s — %s", chosen.artist, chosen.title)

    elif is_confident:
        chosen = releases[0]
        is_known = True
        log.info("Auto-selected: %s — %s (%s) [disc %d/%d]",
                 chosen.artist, chosen.title, chosen.year,
                 chosen.disc_number, chosen.disc_total)
    else:
        # Ambiguous — wait for user choice
        log.info("Ambiguous match (%d options) — waiting for user", len(releases))
        with state.lock:
            state.rip_state = RipState.WAITING_CHOICE
            state.message = f"{len(releases)} résultat{'s' if len(releases) > 1 else ''} — choisissez l'album sur l'interface web (port {cfg.web_port})"
            state.releases = releases
            state.choice_event.clear()

        state.choice_event.wait()

        with state.lock:
            chosen = state.chosen_release
            if chosen is None:
                is_known = False
                chosen = Release(
                    id="unknown",
                    title=f"Unknown Album [{disc_id[:8]}]",
                    artist="Unknown Artist",
                    year="",
                    tracks=[{"number": str(i), "title": f"Track {i:02d}", "length": 0}
                            for i in range(1, total_tracks + 1)],
                    score=0,
                )
            else:
                is_known = True

    # Ensure track list matches actual track count
    while len(chosen.tracks) < total_tracks:
        n = len(chosen.tracks) + 1
        chosen.tracks.append({"number": str(n), "title": f"Track {n:02d}", "length": 0})

    # 3. Rip + encode
    def progress_cb(track_num: int, total: int, phase: str):
        with state.lock:
            state.current_track = track_num
            state.total_tracks = total
            state.progress = int(track_num / total * 75)
            state.message = f"{'Rip' if phase == 'ripping' else 'Encodage'} piste {track_num}/{total} — {chosen.artist} · {chosen.title}"
            state.rip_state = RipState.RIPPING if phase == "ripping" else RipState.ENCODING

    output_files = rip_and_encode_all(
        cfg.cd_device, work_dir, total_tracks, progress_cb,
        fmt=cfg.output_format, mp3_bitrate=cfg.mp3_bitrate,
        cancel_event=state.cancel_event,
    )

    # Check for cancellation
    if state.cancel_event.is_set():
        log.info("Rip cancelled — cleaning up")
        shutil.rmtree(work_dir, ignore_errors=True)
        eject(cfg.cd_device)
        state.set_state(RipState.CANCELLED, "Rip annulé")
        time.sleep(POST_RIP_DELAY)
        state.set_state(RipState.IDLE, "")
        return

    if not any(f for f in output_files if f is not None):
        state.set_state(RipState.ERROR, "Échec du rip — aucun fichier produit")
        with state.lock:
            state.error = f"cdparanoia n'a produit aucun fichier {cfg.output_format.upper()} valide."
        shutil.rmtree(work_dir, ignore_errors=True)
        eject(cfg.cd_device)
        return

    # 4. Cover art
    state.set_state(RipState.TAGGING, "Récupération de la pochette...", 78)
    cover_art = None
    if chosen.cover_url:
        # URL fournie manuellement
        try:
            import requests as _req
            r = _req.get(chosen.cover_url, timeout=15, allow_redirects=True)
            if r.status_code == 200 and "image" in r.headers.get("content-type", ""):
                cover_art = r.content
                log.info("Cover art downloaded from URL (%d bytes)", len(cover_art))
            else:
                log.warning("Cover art URL returned %d / %s", r.status_code, r.headers.get("content-type"))
        except Exception as e:
            log.warning("Failed to download cover art from URL: %s", e)
    elif is_known and chosen.id not in ("unknown", "cdstub", "manual"):
        cover_art = fetch_cover_art(chosen.id)
        if cover_art:
            log.info("Cover art fetched (%d bytes)", len(cover_art))

    # 5. Tag + build file pairs
    fmt_upper = cfg.output_format.upper()
    state.set_state(RipState.TAGGING, f"Tagging des fichiers {fmt_upper}...", 82)
    file_pairs: list[tuple[Path, Path]] = []

    for i, out_path in enumerate(output_files):
        if out_path is None:
            continue
        tag_file(out_path, chosen, i, cover_art)
        rel = build_track_relpath(chosen, i, fmt=cfg.output_format)
        file_pairs.append((out_path, rel))

    # Save cover.jpg alongside tracks
    if cover_art and file_pairs:
        cover_path = work_dir / "cover.jpg"
        cover_path.write_bytes(cover_art)
        album_rel = file_pairs[0][1].parent / "cover.jpg"
        file_pairs.append((cover_path, album_rel))

    # 6. Copy to NAS
    dest_label = cfg.nas_known if is_known else cfg.nas_unknown
    state.set_state(RipState.COPYING, f"Copie vers {dest_label}...", 88)
    success = copy_to_nas(file_pairs, is_known)

    # 7. Cleanup
    shutil.rmtree(work_dir, ignore_errors=True)

    # 8. History
    disc_info = f" (Disc {chosen.disc_number}/{chosen.disc_total})" if chosen.disc_total > 1 else ""
    with state.lock:
        state.history.append({
            "artist": chosen.artist,
            "album":  chosen.title + disc_info,
            "year":   chosen.year,
            "tracks": len([f for f in output_files if f is not None]),
            "dest":   dest_label,
            "ok":     success,
        })

    if success:
        state.set_state(RipState.DONE, f"Terminé : {chosen.artist} — {chosen.title}{disc_info}", 100)
    else:
        state.set_state(RipState.ERROR, "Copie NAS échouée — vérifiez la connexion réseau")
        with state.lock:
            state.error = "Impossible de copier les fichiers vers le NAS."

    eject(cfg.cd_device)
    log.info("Done. Ejected. Waiting for next CD...")
    time.sleep(POST_RIP_DELAY)


def main():
    state = AppState()

    web_thread = threading.Thread(target=run_web, args=(state, WEB_HOST, cfg.web_port), daemon=True)
    web_thread.start()

    log.info("autorip started — web UI on port %d", cfg.web_port)

    while True:
        try:
            process_cd(state)
        except Exception as e:
            log.exception("Unexpected error in main loop: %s", e)
            state.set_state(RipState.ERROR, f"Erreur inattendue: {e}")
            with state.lock:
                state.error = str(e)
            time.sleep(10)


if __name__ == "__main__":
    main()
