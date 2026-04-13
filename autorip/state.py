import threading
from dataclasses import dataclass, field
from typing import Optional
from enum import Enum


class RipState(Enum):
    IDLE           = "idle"
    DETECTING      = "detecting"
    QUERYING       = "querying"
    WAITING_CHOICE = "waiting_choice"
    WAITING_MANUAL = "waiting_manual"
    RIPPING        = "ripping"
    ENCODING       = "encoding"
    TAGGING        = "tagging"
    COPYING        = "copying"
    DONE           = "done"
    CANCELLED      = "cancelled"
    ERROR          = "error"


@dataclass
class Release:
    id: str
    title: str
    artist: str
    year: str
    tracks: list
    score: int
    country: str = ""
    label: str = ""
    disc_number: int = 1
    disc_total: int = 1
    cover_url: str = ""


@dataclass
class AppState:
    rip_state:       RipState          = RipState.IDLE
    message:         str               = ""
    progress:        int               = 0
    current_track:   int               = 0
    total_tracks:    int               = 0
    disc_track_count: int              = 0   # nb pistes réelles sur le disque physique
    releases:        list              = field(default_factory=list)
    chosen_release:  Optional[Release] = None
    history:         list              = field(default_factory=list)
    error:           str               = ""
    choice_event:    threading.Event   = field(default_factory=threading.Event)
    cancel_event:    threading.Event   = field(default_factory=threading.Event)
    lock:            threading.Lock    = field(default_factory=threading.Lock)

    def set_state(self, state: RipState, message: str = "", progress: int = -1):
        with self.lock:
            self.rip_state = state
            if message:
                self.message = message
            if progress >= 0:
                self.progress = progress
            if state not in (RipState.ERROR, RipState.CANCELLED):
                self.error = ""

    def to_dict(self):
        with self.lock:
            return {
                "state":           self.rip_state.value,
                "message":         self.message,
                "progress":        self.progress,
                "current_track":   self.current_track,
                "total_tracks":    self.total_tracks,
                "disc_track_count": self.disc_track_count,
                "error":           self.error,
                "history":         self.history[-20:],
            }
