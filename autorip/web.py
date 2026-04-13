import logging
from collections import deque
from flask import Flask, render_template, request, redirect, url_for, jsonify
from .state import AppState, RipState
from .config import cfg, LOG_FILE

log = logging.getLogger(__name__)

ACTIVE_STATES = {RipState.RIPPING, RipState.ENCODING, RipState.TAGGING, RipState.COPYING}


def create_app(state: AppState) -> Flask:
    app = Flask(__name__, template_folder="../templates", static_folder="../static")
    app.secret_key = "autorip-secret"

    @app.route("/")
    def index():
        return render_template("index.html")

    @app.route("/status")
    def status():
        return jsonify(state.to_dict())

    # ── Choix d'album ────────────────────────────────────────────────────────

    @app.route("/choose")
    def choose():
        with state.lock:
            if state.rip_state != RipState.WAITING_CHOICE:
                return redirect(url_for("index"))
            releases = list(state.releases)
        return render_template("choose.html", releases=releases)

    @app.route("/choose", methods=["POST"])
    def do_choose():
        release_id = request.form.get("release_id")
        with state.lock:
            chosen = next((r for r in state.releases if r.id == release_id), None)
            if chosen:
                state.chosen_release = chosen
            state.choice_event.set()
        return redirect(url_for("index"))

    @app.route("/unknown", methods=["POST"])
    def mark_unknown():
        """Depuis la page choose : passer en mode saisie manuelle."""
        with state.lock:
            state.chosen_release = None
            state.choice_event.set()
        return redirect(url_for("index"))

    # ── Saisie manuelle ──────────────────────────────────────────────────────

    @app.route("/manual")
    def manual_page():
        with state.lock:
            if state.rip_state != RipState.WAITING_MANUAL:
                return redirect(url_for("index"))
            total = state.disc_track_count
        return render_template("manual.html", total_tracks=total)

    @app.route("/manual", methods=["POST"])
    def manual_submit():
        from .state import Release
        action = request.form.get("action", "submit")

        if action == "skip":
            # Rip sans métadonnées
            with state.lock:
                state.chosen_release = None
                state.choice_event.set()
            return redirect(url_for("index"))

        artist = request.form.get("artist", "").strip() or "Unknown Artist"
        title  = request.form.get("title",  "").strip() or "Unknown Album"
        year   = request.form.get("year",   "").strip()
        with state.lock:
            total = state.disc_track_count

        tracks = []
        for i in range(1, total + 1):
            t = request.form.get(f"track_{i}", "").strip() or f"Track {i:02d}"
            tracks.append({"number": str(i), "title": t, "length": 0})

        cover_url = request.form.get("cover_url", "").strip()

        release = Release(
            id="manual",
            title=title,
            artist=artist,
            year=year,
            tracks=tracks,
            score=100,
            cover_url=cover_url,
        )
        with state.lock:
            state.chosen_release = release
            state.choice_event.set()
        return redirect(url_for("index"))

    # ── Annulation ───────────────────────────────────────────────────────────

    @app.route("/cancel", methods=["POST"])
    def cancel():
        with state.lock:
            if state.rip_state in ACTIVE_STATES:
                state.cancel_event.set()
                log.info("Cancel requested via web UI")
        return redirect(url_for("index"))

    # ── Configuration ────────────────────────────────────────────────────────

    @app.route("/config")
    def config_page():
        with state.lock:
            is_active = state.rip_state in ACTIVE_STATES
        return render_template("config.html", cfg=cfg.to_dict(), is_active=is_active)

    @app.route("/config", methods=["POST"])
    def config_save():
        with state.lock:
            if state.rip_state in ACTIVE_STATES:
                return redirect(url_for("config_page"))

        data = {
            "nas_known":        request.form.get("nas_known", "").strip(),
            "nas_unknown":      request.form.get("nas_unknown", "").strip(),
            "nas_user":         request.form.get("nas_user", "").strip(),
            "nas_pass":         request.form.get("nas_pass", "").strip(),
            "cd_device":        request.form.get("cd_device", "").strip(),
            "web_port":         request.form.get("web_port", "5000").strip(),
            "output_format":    request.form.get("output_format", "flac").strip(),
            "mp3_bitrate":      request.form.get("mp3_bitrate", "320").strip(),
            "preferred_country": request.form.get("preferred_country", "").strip().upper(),
        }
        if not data["nas_pass"] and request.form.get("keep_pass") == "1":
            data["nas_pass"] = cfg.nas_pass

        cfg.update(data)
        log.info("Configuration updated via web UI")
        return redirect(url_for("config_page") + "?saved=1")

    # ── API ──────────────────────────────────────────────────────────────────

    @app.route("/api/log")
    def api_log():
        lines = int(request.args.get("lines", 100))
        try:
            with open(LOG_FILE, "r", errors="replace") as f:
                last = list(deque(f, maxlen=lines))
            return jsonify({"lines": [l.rstrip() for l in last]})
        except OSError as e:
            return jsonify({"lines": [f"[Erreur lecture log: {e}]"]})

    return app


def run_web(state: AppState, host: str, port: int):
    app = create_app(state)
    log.info("Web UI available at http://%s:%d", host if host != "0.0.0.0" else "<ip>", port)
    app.run(host=host, port=port, debug=False, use_reloader=False)
