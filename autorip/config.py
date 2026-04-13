import os
from pathlib import Path

ENV_FILE = Path("/etc/autorip.env")

# ── Constantes non configurables ──────────────────────────────────────────────
MOUNT_KNOWN          = "/mnt/autorip_known"
MOUNT_UNKNOWN        = "/mnt/autorip_unknown"
WORK_DIR             = "/tmp/autorip_work"
CONFIDENCE_THRESHOLD = 85
WEB_HOST             = "0.0.0.0"
MB_APP_NAME          = "autorip"
MB_APP_VERSION       = "1.0"
MB_APP_CONTACT       = "autorip@localhost"
LOG_FILE             = "/var/log/autorip.log"
POLL_INTERVAL        = 3
POST_RIP_DELAY       = 5


class Config:
    """Paramètres configurables — lus depuis /etc/autorip.env au démarrage,
    modifiables en live via l'interface web et persistés dans ce même fichier."""

    def __init__(self):
        self._load_env_file()
        self.nas_known      = os.getenv("AUTORIP_NAS_KNOWN",    "//10.0.0.2/Plex/Musique")
        self.nas_unknown    = os.getenv("AUTORIP_NAS_UNKNOWN",  "//10.0.0.2/Music")
        self.nas_user       = os.getenv("AUTORIP_NAS_USER",     "")
        self.nas_pass       = os.getenv("AUTORIP_NAS_PASS",     "")
        self.cd_device      = os.getenv("AUTORIP_CD_DEVICE",    "/dev/sr0")
        self.web_port       = int(os.getenv("AUTORIP_WEB_PORT", "5000"))
        self.output_format      = os.getenv("AUTORIP_FORMAT",       "flac")   # flac | mp3 | wav
        self.mp3_bitrate        = int(os.getenv("AUTORIP_MP3_BITRATE", "320"))
        self.preferred_country  = os.getenv("AUTORIP_COUNTRY", "")

    @property
    def smb_opts(self) -> str:
        if self.nas_user:
            return (
                f"username={self.nas_user},password={self.nas_pass},"
                "vers=3.0,iocharset=utf8,uid=root,gid=root"
            )
        return "guest,vers=3.0,iocharset=utf8,uid=root,gid=root"

    def update(self, data: dict):
        """Met à jour les attributs et persiste dans ENV_FILE."""
        int_fields = {"web_port", "mp3_bitrate"}
        fields = ("nas_known", "nas_unknown", "nas_user", "nas_pass",
                  "cd_device", "web_port", "output_format", "mp3_bitrate",
                  "preferred_country")
        for key in fields:
            if key in data:
                val = data[key]
                setattr(self, key, int(val) if key in int_fields else val)
        self._save_env_file()

    def to_dict(self) -> dict:
        return {
            "nas_known":     self.nas_known,
            "nas_unknown":   self.nas_unknown,
            "nas_user":      self.nas_user,
            "nas_pass":      self.nas_pass,
            "cd_device":     self.cd_device,
            "web_port":      self.web_port,
            "output_format":     self.output_format,
            "mp3_bitrate":       self.mp3_bitrate,
            "preferred_country": self.preferred_country,
        }

    # ── privé ─────────────────────────────────────────────────────────────────

    def _load_env_file(self):
        if not ENV_FILE.exists():
            return
        for line in ENV_FILE.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, _, v = line.partition("=")
                os.environ[k.strip()] = v.strip()

    def _save_env_file(self):
        lines = [
            f"AUTORIP_NAS_KNOWN={self.nas_known}",
            f"AUTORIP_NAS_UNKNOWN={self.nas_unknown}",
            f"AUTORIP_NAS_USER={self.nas_user}",
            f"AUTORIP_NAS_PASS={self.nas_pass}",
            f"AUTORIP_CD_DEVICE={self.cd_device}",
            f"AUTORIP_WEB_PORT={self.web_port}",
            f"AUTORIP_FORMAT={self.output_format}",
            f"AUTORIP_MP3_BITRATE={self.mp3_bitrate}",
            f"AUTORIP_COUNTRY={self.preferred_country}",
        ]
        try:
            ENV_FILE.write_text("\n".join(lines) + "\n")
            ENV_FILE.chmod(0o600)
        except OSError as e:
            import logging
            logging.getLogger(__name__).warning("Cannot write %s: %s", ENV_FILE, e)


cfg = Config()
