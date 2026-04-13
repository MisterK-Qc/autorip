import logging
from pathlib import Path
from typing import Optional

from mutagen.flac import FLAC, Picture
from mutagen.id3 import (
    ID3, ID3NoHeaderError,
    TIT2, TRCK, TALB, TPE1, TPE2, TDRC, TPUB, APIC,
)
from mutagen.id3 import PictureType

from .state import Release

log = logging.getLogger(__name__)


def tag_file(file_path: Path, release: Release, track_index: int,
             cover_art: Optional[bytes] = None) -> bool:
    ext = file_path.suffix.lower()
    if ext == ".flac":
        return _tag_flac(file_path, release, track_index, cover_art)
    if ext == ".mp3":
        return _tag_mp3(file_path, release, track_index, cover_art)
    # WAV — no tagging
    return True


def _tag_flac(flac_path: Path, release: Release, track_index: int,
              cover_art: Optional[bytes] = None) -> bool:
    try:
        audio = FLAC(str(flac_path))
        track = release.tracks[track_index] if track_index < len(release.tracks) else {}

        audio["TITLE"]       = [track.get("title") or f"Track {track_index + 1:02d}"]
        audio["TRACKNUMBER"] = [f"{track_index + 1:02d}"]
        audio["TRACKTOTAL"]  = [str(len(release.tracks))]
        audio["ALBUM"]       = [release.title]
        audio["ARTIST"]      = [release.artist]
        audio["ALBUMARTIST"] = [release.artist]
        if release.year:
            audio["DATE"] = [release.year]
        if release.label:
            audio["ORGANIZATION"] = [release.label]
        if release.id not in ("unknown", "cdstub"):
            audio["MUSICBRAINZ_RELEASEID"] = [release.id]

        if cover_art:
            pic = Picture()
            pic.type = PictureType.COVER_FRONT
            pic.mime = "image/jpeg"
            pic.data = cover_art
            audio.clear_pictures()
            audio.add_picture(pic)

        audio.save()
        return True
    except Exception as e:
        log.error("FLAC tagging failed for %s: %s", flac_path, e)
        return False


def _tag_mp3(mp3_path: Path, release: Release, track_index: int,
             cover_art: Optional[bytes] = None) -> bool:
    try:
        try:
            tags = ID3(str(mp3_path))
        except ID3NoHeaderError:
            tags = ID3()

        track = release.tracks[track_index] if track_index < len(release.tracks) else {}
        title = track.get("title") or f"Track {track_index + 1:02d}"
        track_num = f"{track_index + 1}/{len(release.tracks)}"

        tags.add(TIT2(encoding=3, text=title))
        tags.add(TRCK(encoding=3, text=track_num))
        tags.add(TALB(encoding=3, text=release.title))
        tags.add(TPE1(encoding=3, text=release.artist))
        tags.add(TPE2(encoding=3, text=release.artist))
        if release.year:
            tags.add(TDRC(encoding=3, text=release.year))
        if release.label:
            tags.add(TPUB(encoding=3, text=release.label))

        if cover_art:
            tags.add(APIC(
                encoding=3,
                mime="image/jpeg",
                type=PictureType.COVER_FRONT,
                desc="Cover",
                data=cover_art,
            ))

        tags.save(str(mp3_path))
        return True
    except Exception as e:
        log.error("MP3 tagging failed for %s: %s", mp3_path, e)
        return False


def build_track_relpath(release: Release, track_index: int, fmt: str = "flac") -> Path:
    """Build relative path: Artist/Year - Album[/Disc X]/TrackNum - Title.ext"""
    track = release.tracks[track_index] if track_index < len(release.tracks) else {}
    artist = _safe_name(release.artist)
    album  = _safe_name(release.title)
    if release.year:
        album = f"{release.year} - {album}"
    track_num = f"{track_index + 1:02d}"
    title = _safe_name(track.get("title") or f"Track {track_num}")
    base = Path(artist) / album
    if release.disc_total > 1:
        base = base / f"Disc {release.disc_number}"
    return base / f"{track_num} - {title}.{fmt}"


def _safe_name(name: str) -> str:
    return "".join(c if c not in r'\/:*?"<>|' else "_" for c in name).strip(". ")
