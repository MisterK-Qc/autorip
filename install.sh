#!/usr/bin/env bash
set -euo pipefail

# ──────────────────────────────────────────────────────────────────────────────
# AutoRip install script — Debian
# ──────────────────────────────────────────────────────────────────────────────

# 1. Must run as root
if [[ "$EUID" -ne 0 ]]; then
    echo "ERROR: Ce script doit être exécuté en tant que root." >&2
    exit 1
fi

# ── Configuration NAS ────────────────────────────────────────────────────────
echo ""
echo "=== Configuration du NAS ==="
echo ""

read -rp "Adresse IP du NAS [10.0.0.2]: " NAS_IP
NAS_IP="${NAS_IP:-10.0.0.2}"

read -rp "Partage pour albums identifiés  [Plex/Musique]: " NAS_KNOWN_PATH
NAS_KNOWN_PATH="${NAS_KNOWN_PATH:-Plex/Musique}"

read -rp "Partage pour albums inconnus    [Music]: " NAS_UNKNOWN_PATH
NAS_UNKNOWN_PATH="${NAS_UNKNOWN_PATH:-Music}"

read -rp "Utilisateur SMB (laisser vide pour accès guest): " NAS_USER
NAS_USER="${NAS_USER:-}"

NAS_PASS=""
if [[ -n "$NAS_USER" ]]; then
    read -rsp "Mot de passe SMB: " NAS_PASS
    echo ""
fi

read -rp "Périphérique CD [/dev/sr0]: " CD_DEVICE
CD_DEVICE="${CD_DEVICE:-/dev/sr0}"

read -rp "Port interface web [5000]: " WEB_PORT
WEB_PORT="${WEB_PORT:-5000}"

echo ""

# ── Installation des paquets ─────────────────────────────────────────────────
echo "==> Mise à jour des paquets..."
apt-get update -qq

echo "==> Installation des dépendances système..."
apt-get install -y \
    python3 \
    python3-venv \
    python3-pip \
    cdparanoia \
    flac \
    lame \
    libdiscid-dev \
    cifs-utils \
    eject

# ── Copie des fichiers ────────────────────────────────────────────────────────
echo "==> Copie des fichiers vers /opt/autorip/..."
mkdir -p /opt/autorip
cp -r autorip main.py requirements.txt templates static \
      autorip.service 99-autorip.rules /opt/autorip/

# ── Virtualenv Python ─────────────────────────────────────────────────────────
echo "==> Création du virtualenv Python..."
python3 -m venv /opt/autorip/venv

echo "==> Installation des dépendances Python..."
/opt/autorip/venv/bin/pip install --quiet --upgrade pip
/opt/autorip/venv/bin/pip install --quiet -r /opt/autorip/requirements.txt

# ── Fichier de configuration ──────────────────────────────────────────────────
echo "==> Écriture de /etc/autorip.env..."
cat > /etc/autorip.env <<EOF
AUTORIP_NAS_KNOWN=//${NAS_IP}/${NAS_KNOWN_PATH}
AUTORIP_NAS_UNKNOWN=//${NAS_IP}/${NAS_UNKNOWN_PATH}
AUTORIP_NAS_USER=${NAS_USER}
AUTORIP_NAS_PASS=${NAS_PASS}
AUTORIP_CD_DEVICE=${CD_DEVICE}
AUTORIP_WEB_PORT=${WEB_PORT}
EOF
chmod 600 /etc/autorip.env

# ── Log ───────────────────────────────────────────────────────────────────────
echo "==> Création du fichier de log..."
touch /var/log/autorip.log
chmod 640 /var/log/autorip.log

# ── Systemd ───────────────────────────────────────────────────────────────────
echo "==> Installation du service systemd..."
cp /opt/autorip/autorip.service /etc/systemd/system/autorip.service

# ── Udev ─────────────────────────────────────────────────────────────────────
echo "==> Installation de la règle udev..."
cp /opt/autorip/99-autorip.rules /etc/udev/rules.d/99-autorip.rules

# ── Démarrage ─────────────────────────────────────────────────────────────────
echo "==> Activation et démarrage du service..."
systemctl daemon-reload
systemctl enable autorip
systemctl start autorip

echo "==> Rechargement des règles udev..."
udevadm control --reload-rules

# ── Résumé ────────────────────────────────────────────────────────────────────
IP=$(hostname -I | awk '{print $1}')
echo ""
echo "============================================================"
echo "  Installation terminée. Interface web: http://${IP}:${WEB_PORT}"
echo "============================================================"
echo ""
echo "  Configuration: /etc/autorip.env"
echo ""
echo "  Commandes utiles:"
echo "    systemctl status autorip      — état du daemon"
echo "    journalctl -u autorip -f      — logs en temps réel"
echo "    tail -f /var/log/autorip.log  — fichier de log"
echo ""
