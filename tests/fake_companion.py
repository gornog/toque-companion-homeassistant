"""Faithful local aiohttp fake Toque Companion v1 (0.10.0 - 0.17.0) server for deterministic tests."""

from __future__ import annotations

import asyncio
import base64
import binascii
from dataclasses import dataclass, field
import hmac
import secrets
from typing import Any
import unicodedata

from aiohttp import web

from custom_components.toque_companion.api import compute_proof, sha256_hex


@dataclass
class PairedClient:
    id: str
    number: int
    token_hash: str
    method: str = "code"
    paired_at: int = 1795340000000
    last_seen_at: int = 1795340000000
    label: str = ""
    read_only: bool = False


@dataclass
class FakeCompanionServer:
    """In-memory Toque Companion v1 HTTP server implementing 0.10 - 0.17 endpoints."""

    robot_id: str = "a1b2c3d4e5f6"
    robot_name: str = "Monsieur Cuisine Connect"
    app_version: str = "0.17.0"
    model: str = "mc-connect"
    protocol: int = 1
    service: str = "toque-companion"

    # Protocol behavior flags
    supports_rename: bool = True
    supports_if_idle: bool = True

    # Pairing state
    pairing_code: str | None = None
    pairing_secret: str | None = None
    pairing_expired: bool = False
    pairing_failures: int = 0
    pairing_dead: bool = False
    max_phones: int = 8

    # Proof / fault injection
    corrupt_proof: bool = False
    action_override: dict[str, tuple[int, str, str]] = field(default_factory=dict)

    # Recorded telemetry for assertions
    seen_auth_headers: list[tuple[str, str, str | None]] = field(default_factory=list)
    action_calls: list[str] = field(default_factory=list)
    recorded_requests: list[tuple[str, str, dict[str, Any] | None]] = field(
        default_factory=list
    )
    image_get_calls: list[str] = field(default_factory=list)
    active_long_polls: int = 0
    max_concurrent_long_polls: int = 0

    def __post_init__(self) -> None:
        self.phones: dict[str, PairedClient] = {}
        self.revision: int = 1
        self.server_time_ms: int = 1795340084000
        self.journal_entries: list[dict[str, Any]] = []
        self.recipe_images: dict[str, tuple[bytes, str]] = {}
        self.streamed_recipe_images: dict[str, tuple[list[bytes], str]] = {}
        self.recipe_notes: dict[str, str] = {}
        self._rev_event = asyncio.Event()
        self._waiters: dict[str, asyncio.Event] = {}
        self._runner: web.AppRunner | None = None
        self.host: str = "127.0.0.1"
        self.port: int = 0
        self.robot_accent: str = "#FF8A3D"
        self.robot_theme: str = "dark"
        self.machine: dict[str, Any] = {
            "link": "READY",
            "linkLabel": "Base prête",
            "ready": True,
            "faultCode": "",
            "faultMessage": "",
            "hasSample": True,
            "tempC": 42,
            "targetTempC": 0,
            "hot": False,
            "weightG": 120,
            "scaleStable": True,
            "lidOpen": False,
            "bowlDetected": True,
            "bowlRemoved": False,
            "motorOn": False,
            "heaterOn": False,
            "turbo": False,
            "weightValid": True,
            "heating": False,
            "speedLevel": 0,
            "rpm": 0,
            "mode": "HARDWARE",
        }
        self.job: dict[str, Any] | None = None
        self.session: dict[str, Any] | None = None
        self.suspended_session: dict[str, Any] | None = None
        self.waiting: dict[str, Any] | None = None
        self.last_activity: dict[str, Any] | None = None
        self.can: dict[str, dict[str, Any]] = {
            "pause": {"allowed": False, "code": "nothing_running", "reason": "Aucun programme en cours"},
            "resume": {"allowed": False, "code": "not_paused", "reason": "Le programme n'est pas en pause"},
            "stop": {"allowed": False, "code": "nothing_running", "reason": "Aucun programme en cours"},
            "adjust": {"allowed": False, "code": "nothing_running", "reason": "Aucun programme réglable"},
            "tare": {"allowed": True, "code": "", "reason": ""},
            "sendRecipe": {"allowed": True, "code": "", "reason": ""},
            "removeWaiting": {"allowed": False, "code": "no_waiting", "reason": "Aucune recette en attente"},
            "start": {"allowed": True, "code": "", "reason": ""},
            "clear": {"allowed": False, "code": "nothing_ended", "reason": "Aucun programme terminé"},
            "favorite": {"allowed": True, "code": "", "reason": ""},
            "stopRecipe": {"allowed": False, "code": "no_recipe", "reason": "Aucune recette en cours"},
            "editRecipes": {"allowed": False, "code": "unsupported", "reason": ""},
            "setAppearance": {"allowed": True, "code": "", "reason": ""},
            "renamePhone": {"allowed": True, "code": "", "reason": ""},
            "skipPreheat": {"allowed": False, "code": "no_preheat", "reason": "Pas de préchauffage en cours"},
        }

    # ------------------------------------------------------------------ lifecycle

    async def start(self) -> None:
        app = web.Application(client_max_size=8 * 1024 * 1024)
        app.router.add_get("/api/hello", self._handle_hello)
        app.router.add_post("/api/pair", self._handle_pair)
        app.router.add_post("/api/prove", self._handle_prove)
        app.router.add_get("/api/robot", self._handle_robot)
        app.router.add_get("/api/state", self._handle_state)
        app.router.add_get("/api/journal", self._handle_journal)
        app.router.add_get("/api/recipes/{recipe_id}/image", self._handle_get_recipe_image)
        app.router.add_post("/api/recipes/{recipe_id}/image", self._handle_set_recipe_image)
        app.router.add_post("/api/recipes/{recipe_id}/notes", self._handle_set_recipe_notes)
        app.router.add_post("/api/machine/{action}", self._handle_machine)
        app.router.add_post("/api/session/stop", self._handle_stop_recipe)
        app.router.add_post("/api/waiting", self._handle_send_waiting)
        app.router.add_post("/api/waiting/if-idle", self._handle_send_waiting_if_idle)
        app.router.add_delete("/api/waiting", self._handle_remove_waiting)
        app.router.add_post("/api/robot/appearance", self._handle_appearance)
        app.router.add_post("/api/phones/me", self._handle_rename_me)
        app.router.add_delete("/api/phones/me", self._handle_forget)

        self._runner = web.AppRunner(app)
        await self._runner.setup()
        site = web.TCPSite(self._runner, self.host, 0)
        await site.start()
        self.port = site._server.sockets[0].getsockname()[1]

    async def stop(self) -> None:
        self._wake_all()
        if self._runner is not None:
            await self._runner.cleanup()
            self._runner = None

    # ------------------------------------------------------------------ helpers

    def open_pairing(self, code: str = "482913", secret: str | None = None) -> tuple[str, str]:
        self.pairing_code = code
        self.pairing_secret = secret or secrets.token_hex(16)
        self.pairing_expired = False
        self.pairing_failures = 0
        self.pairing_dead = False
        return self.pairing_code, self.pairing_secret

    def qr_text(self) -> str:
        assert self.pairing_secret is not None
        return (
            f"toque://pair?v={self.protocol}&h={self.host}&p={self.port}"
            f"&s={self.pairing_secret}&r={self.robot_id}"
        )

    def add_paired_client(
        self,
        token: str | None = None,
        phone_id: str | None = None,
        *,
        read_only: bool = False,
        label: str = "",
    ) -> tuple[str, str]:
        tok = token or secrets.token_hex(32)
        pid = phone_id or secrets.token_hex(4)
        num = len(self.phones) + 1
        self.phones[pid] = PairedClient(
            id=pid,
            number=num,
            token_hash=sha256_hex(tok),
            read_only=read_only,
            label=label,
        )
        return tok, pid

    def bump_revision(self, new_revision: int | None = None) -> int:
        self.revision = new_revision if new_revision is not None else self.revision + 1
        self._wake_all()
        return self.revision

    def add_journal_entry(
        self,
        *,
        kind: str,
        alert: str,
        text: str,
        detail: str = "",
        age_ms: int = 0,
        seq: int | None = None,
    ) -> dict[str, Any]:
        next_seq = seq if seq is not None else (self.journal_entries[0]["seq"] + 1 if self.journal_entries else 1)
        entry = {
            "seq": next_seq,
            "at": self.server_time_ms - age_ms,
            "kind": kind,
            "text": text,
            "alert": alert,
            "origin": {"kind": "robot", "phoneId": "", "name": "", "self": False},
            "activityId": 1,
            "stepIndex": -1,
            "elapsedMs": 0,
            "detail": detail,
        }
        self.journal_entries.insert(0, entry)
        self.bump_revision()
        return entry

    def _wake_all(self) -> None:
        self._rev_event.set()
        self._rev_event = asyncio.Event()
        for ev in list(self._waiters.values()):
            ev.set()

    def _authenticate(self, request: web.Request) -> PairedClient | None:
        auth = request.headers.get("Authorization")
        self.seen_auth_headers.append((request.method, request.path, auth))
        if not auth or not auth.lower().startswith("bearer "):
            return None
        token = auth[7:].strip()
        if len(token) != 64:
            return None
        token_hash = sha256_hex(token)
        for phone in self.phones.values():
            if hmac.compare_digest(phone.token_hash, token_hash):
                return phone
        return None

    @staticmethod
    def _err(status: int, code: str, message: str) -> web.Response:
        return web.json_response({"error": {"code": code, "message": message}}, status=status)

    @staticmethod
    def _read_only_err() -> web.Response:
        return FakeCompanionServer._err(
            403,
            "read_only",
            "Ce téléphone est en lecture seule : les commandes se font sur le robot",
        )

    def _robot_wire(self) -> dict[str, Any]:
        return {
            "id": self.robot_id,
            "name": self.robot_name,
            "appVersion": self.app_version,
            "language": "fr",
            "protocol": self.protocol,
            "model": self.model,
            "accent": self.robot_accent,
            "theme": self.robot_theme,
        }

    def _phone_wire(self, p: PairedClient) -> dict[str, Any]:
        default_name = f"Téléphone {p.number}"
        wire: dict[str, Any] = {
            "id": p.id,
            "number": p.number,
            "name": p.label or default_name,
            "pairedAt": p.paired_at,
            "lastSeenAt": p.last_seen_at,
            "method": p.method,
        }
        if p.label:
            wire["label"] = p.label
            wire["defaultName"] = default_name
        if p.read_only:
            wire["readOnly"] = True
        return wire

    def _can_for_phone(self, phone: PairedClient) -> dict[str, dict[str, Any]]:
        if not self.supports_rename:
            base = {k: dict(v) for k, v in self.can.items() if k != "renamePhone"}
        else:
            base = {k: dict(v) for k, v in self.can.items()}
        if not phone.read_only:
            return base
        no = {
            "allowed": False,
            "code": "read_only",
            "reason": "Ce téléphone est en lecture seule : les commandes se font sur le robot",
        }
        return {
            k: (dict(v) if k == "renamePhone" else dict(no))
            for k, v in base.items()
        }

    def _state_wire(self, phone: PairedClient) -> dict[str, Any]:
        wire: dict[str, Any] = {
            "protocol": self.protocol,
            "revision": self.revision,
            "serverTime": self.server_time_ms,
            "robot": self._robot_wire(),
            "me": self._phone_wire(phone),
            "machine": dict(self.machine),
            "job": dict(self.job) if self.job is not None else None,
            "can": self._can_for_phone(phone),
            "session": dict(self.session) if self.session is not None else None,
            "waiting": dict(self.waiting) if self.waiting is not None else None,
            "last": dict(self.last_activity) if self.last_activity is not None else None,
            "journalSeq": self.journal_entries[0]["seq"] if self.journal_entries else 0,
            "limits": {"temperaturesC": [37, 60, 100, 120], "maxSpeed": 10},
        }
        if self.session is None and self.suspended_session is not None:
            wire["suspendedSession"] = dict(self.suspended_session)
        return wire

    # ------------------------------------------------------------------ routes

    async def _handle_hello(self, request: web.Request) -> web.Response:
        pairing_open = (
            self.pairing_code is not None
            and not self.pairing_expired
            and not self.pairing_dead
        )
        return web.json_response(
            {"service": self.service, "protocol": self.protocol, "pairing": pairing_open}
        )

    async def _handle_pair(self, request: web.Request) -> web.Response:
        body = await request.json()
        code = body.get("code")
        secret = body.get("secret")
        if bool(code) == bool(secret):
            return self._err(400, "bad_request", "Give either code or secret")
        if self.pairing_code is None:
            return self._err(410, "pairing_closed", "Aucun code d'appairage en cours")
        if self.pairing_dead:
            return self._err(410, "code_dead", "Trop d'essais")
        if self.pairing_expired:
            return self._err(410, "code_expired", "Code expiré")

        matched = (
            hmac.compare_digest(str(code), self.pairing_code)
            if code is not None
            else hmac.compare_digest(str(secret), self.pairing_secret or "")
        )
        if not matched:
            self.pairing_failures += 1
            if self.pairing_failures >= 5:
                self.pairing_dead = True
                return self._err(410, "code_dead", "Trop d'essais")
            return self._err(403, "wrong_code", "Code incorrect")

        if len(self.phones) >= self.max_phones:
            return self._err(409, "too_many_phones", "Trop de téléphones appairés")

        token = secrets.token_hex(32)
        phone_id = secrets.token_hex(4)
        num = 1
        used = {p.number for p in self.phones.values()}
        while num in used:
            num += 1
        phone = PairedClient(
            id=phone_id,
            number=num,
            token_hash=sha256_hex(token),
            method="code" if code is not None else "qr",
        )
        self.phones[phone_id] = phone
        self.pairing_code = None
        self.pairing_secret = None
        return web.json_response(
            {
                "token": token,
                "phone": self._phone_wire(phone),
                "robot": self._robot_wire(),
            }
        )

    async def _handle_prove(self, request: web.Request) -> web.Response:
        body = await request.json()
        phone_id = str(body.get("phoneId") or "")
        nonce = str(body.get("nonce") or "")
        if len(phone_id) != 8 or len(nonce) != 32:
            return self._err(400, "bad_request", "phoneId (8 hex) and nonce (32 hex) required")
        phone = self.phones.get(phone_id)
        if phone is None or self.corrupt_proof:
            key = sha256_hex("decoy-" + phone_id)
        else:
            key = phone.token_hash
        proof = compute_proof(key, nonce, self.robot_id, self.host)
        return web.json_response({"proof": proof})

    async def _handle_robot(self, request: web.Request) -> web.Response:
        phone = self._authenticate(request)
        if phone is None:
            return self._err(401, "unauthorized", "Non appairé")
        return web.json_response({"robot": self._robot_wire(), "phone": self._phone_wire(phone)})

    async def _handle_state(self, request: web.Request) -> web.Response:
        phone = self._authenticate(request)
        if phone is None:
            return self._err(401, "unauthorized", "Non appairé")

        since_raw = request.query.get("since")
        if since_raw is not None:
            since = int(since_raw)
            wait = min(120, max(0, int(request.query.get("wait", "20"))))
            replace = request.query.get("replace") == "1"
            if replace and phone.id in self._waiters:
                self._waiters[phone.id].set()

            if since == self.revision and wait > 0:
                my_ev = asyncio.Event()
                self._waiters[phone.id] = my_ev
                rev_ev = self._rev_event
                self.active_long_polls += 1
                self.max_concurrent_long_polls = max(
                    self.max_concurrent_long_polls, self.active_long_polls
                )
                try:
                    t1 = asyncio.create_task(my_ev.wait())
                    t2 = asyncio.create_task(rev_ev.wait())
                    _done, pending = await asyncio.wait(
                        {t1, t2}, timeout=wait, return_when=asyncio.FIRST_COMPLETED
                    )
                    for t in pending:
                        t.cancel()
                finally:
                    self.active_long_polls -= 1
                    if self._waiters.get(phone.id) is my_ev:
                        self._waiters.pop(phone.id, None)

        return web.json_response(self._state_wire(phone))

    async def _handle_journal(self, request: web.Request) -> web.Response:
        phone = self._authenticate(request)
        if phone is None:
            return self._err(401, "unauthorized", "Non appairé")
        after = int(request.query.get("after", "0"))
        limit = int(request.query.get("limit", "100"))
        entries = [e for e in self.journal_entries if e["seq"] > after][:limit]
        last_seq = self.journal_entries[0]["seq"] if self.journal_entries else 0
        return web.json_response({"lastSeq": last_seq, "entries": entries, "activities": []})

    async def _read_optional_json(self, request: web.Request) -> dict[str, Any] | None:
        raw = await request.read()
        if not raw:
            return None
        return await request.json()

    async def _handle_machine(self, request: web.Request) -> web.Response:
        phone = self._authenticate(request)
        if phone is None:
            return self._err(401, "unauthorized", "Non appairé")
        if phone.read_only:
            return self._read_only_err()
        action = request.match_info["action"]
        body = await self._read_optional_json(request)
        self.action_calls.append(action)
        self.recorded_requests.append((request.method, request.path, body))

        if action in self.action_override:
            status, code, msg = self.action_override[action]
            return self._err(status, code, msg)

        can_key = "skipPreheat" if action == "skip-preheat" else action
        perm = self.can.get(can_key)
        if not perm or not perm.get("allowed"):
            return self._err(
                409,
                (perm or {}).get("code", "refused"),
                (perm or {}).get("reason", "Action refusée"),
            )

        if action == "tare":
            self.machine["weightG"] = 0
        elif action == "skip-preheat" and self.job is not None:
            self.job["preheating"] = False
            self.job["counting"] = True
            self.can["skipPreheat"] = {
                "allowed": False,
                "code": "no_preheat",
                "reason": "Pas de préchauffage en cours",
            }
        elif action == "pause" and self.job is not None:
            self.job["state"] = "PAUSED"
            self.job["counting"] = False
            self.can["pause"] = {"allowed": False, "code": "nothing_running", "reason": "Déjà en pause"}
            self.can["resume"] = {"allowed": True, "code": "", "reason": ""}
        elif action == "resume" and self.job is not None:
            self.job["state"] = "RUNNING"
            self.job["counting"] = True
            self.can["pause"] = {"allowed": True, "code": "", "reason": ""}
            self.can["resume"] = {"allowed": False, "code": "not_paused", "reason": "En cours"}
        elif action == "stop" and self.job is not None:
            self.job["state"] = "ABORTED"
            self.job["counting"] = False
            self.can["pause"] = {"allowed": False, "code": "nothing_running", "reason": "Arrêté"}
            self.can["stop"] = {"allowed": False, "code": "nothing_running", "reason": "Arrêté"}
            self.can["clear"] = {"allowed": True, "code": "", "reason": ""}
        elif action == "clear":
            self.job = None
            self.can["clear"] = {"allowed": False, "code": "nothing_ended", "reason": "Rien"}
        elif action == "start" and isinstance(body, dict):
            secs = int(body["seconds"])
            self.job = {
                "kind": "MANUAL",
                "kindLabel": "Cuisson manuelle",
                "label": "Cuisson manuelle",
                "state": "RUNNING",
                "counting": True,
                "endReason": "",
                "phaseIndex": 0,
                "phaseCount": 1,
                "elapsedMs": 0,
                "totalMs": secs * 1000,
                "remainingMs": secs * 1000,
                "speed": int(body["speed"]),
                "tempLevel": 0,
                "tempC": int(body["tempC"]),
                "reverse": bool(body["reverse"]),
                "accessory": str(body["accessory"]),
                "hotBlendConfirmed": False,
                "startedAt": self.server_time_ms,
                "waitingStop": False,
                "pause": None,
            }
            self.can["pause"] = {"allowed": True, "code": "", "reason": ""}
            self.can["stop"] = {"allowed": True, "code": "", "reason": ""}
            self.can["adjust"] = {"allowed": True, "code": "", "reason": ""}
        elif action == "adjust" and isinstance(body, dict) and self.job is not None:
            if "speed" in body:
                self.job["speed"] = int(body["speed"])
            if "tempC" in body:
                self.job["tempC"] = int(body["tempC"])
            if "reverse" in body:
                self.job["reverse"] = bool(body["reverse"])
            if "totalMs" in body:
                self.job["totalMs"] = int(body["totalMs"])
                self.job["remainingMs"] = int(body["totalMs"])
            if "addMs" in body:
                self.job["totalMs"] += int(body["addMs"])
                self.job["remainingMs"] += int(body["addMs"])

        rev = self.bump_revision()
        return web.json_response({"ok": True, "revision": rev})

    async def _handle_stop_recipe(self, request: web.Request) -> web.Response:
        phone = self._authenticate(request)
        if phone is None:
            return self._err(401, "unauthorized", "Non appairé")
        if phone.read_only:
            return self._read_only_err()
        self.recorded_requests.append((request.method, request.path, None))
        perm = self.can.get("stopRecipe")
        if not perm or not perm.get("allowed"):
            return self._err(409, "no_recipe", "Aucune recette en cours sur le robot")
        self.session = None
        self.can["stopRecipe"] = {"allowed": False, "code": "no_recipe", "reason": "Aucune recette"}
        rev = self.bump_revision()
        return web.json_response({"ok": True, "revision": rev})

    async def _handle_send_waiting(
        self, request: web.Request, *, only_if_idle: bool = False
    ) -> web.Response:
        phone = self._authenticate(request)
        if phone is None:
            return self._err(401, "unauthorized", "Non appairé")
        if phone.read_only:
            return self._read_only_err()
        body = await request.json()
        self.recorded_requests.append((request.method, request.path, body))
        if only_if_idle and (
            self.waiting is not None
            or self.session is not None
            or self.suspended_session is not None
            or self.job is not None
        ):
            return self._err(
                409,
                "waiting_conflict",
                "Le robot est occupé ou une recette attend déjà",
            )
        rid = str(body.get("recipeId") or "").strip()
        if not rid:
            return self._err(400, "bad_request", "Missing recipeId")
        self.waiting = {
            "recipeId": rid,
            "title": rid,
            "stepCount": 3,
            "totalMinutes": 20,
            "servings": 4,
            "category": "Soupes",
            "user": rid.startswith("perso-"),
            "hasImage": rid in self.recipe_images,
            "sentAt": self.server_time_ms,
        }
        self.can["removeWaiting"] = {"allowed": True, "code": "", "reason": ""}
        rev = self.bump_revision()
        return web.json_response({"ok": True, "revision": rev})

    async def _handle_send_waiting_if_idle(self, request: web.Request) -> web.Response:
        if not self.supports_if_idle:
            return self._err(404, "not_found", "Not found")
        return await self._handle_send_waiting(request, only_if_idle=True)

    async def _handle_get_recipe_image(self, request: web.Request) -> web.StreamResponse:
        phone = self._authenticate(request)
        if phone is None:
            return self._err(401, "unauthorized", "Non appairé")
        rid = request.match_info["recipe_id"]
        self.image_get_calls.append(rid)
        streamed = self.streamed_recipe_images.get(rid)
        if streamed is not None:
            chunks, content_type = streamed
            resp = web.StreamResponse(
                status=200,
                headers={
                    "Content-Type": content_type,
                    "Cache-Control": "private, max-age=3600",
                },
            )
            await resp.prepare(request)
            for chunk in chunks:
                await resp.write(chunk)
                await asyncio.sleep(0.01)
            await resp.write_eof()
            return resp
        img = self.recipe_images.get(rid)
        if img is None:
            return self._err(404, "not_found", "No image")
        data, content_type = img
        return web.Response(
            body=data,
            content_type=content_type,
            headers={"Cache-Control": "private, max-age=3600"},
        )

    async def _handle_set_recipe_image(self, request: web.Request) -> web.Response:
        phone = self._authenticate(request)
        if phone is None:
            return self._err(401, "unauthorized", "Non appairé")
        if phone.read_only:
            return self._read_only_err()
        rid = request.match_info["recipe_id"]
        body = await request.json()
        self.recorded_requests.append((request.method, request.path, body))
        if set(body.keys()) != {"type", "data"}:
            return self._err(400, "bad_request", "Body must be type and data")
        ctype = body.get("type")
        data_b64 = body.get("data")
        if ctype not in ("image/jpeg", "image/png", "image/webp") or not isinstance(
            data_b64, str
        ):
            return self._err(400, "bad_request", "Invalid type or data")
        try:
            raw = base64.b64decode(data_b64, validate=True)
        except (binascii.Error, ValueError):
            return self._err(400, "bad_request", "data is not valid base64")
        if not raw:
            return self._err(400, "bad_request", "Empty image")
        if len(raw) > 4 * 1024 * 1024:
            return self._err(413, "too_large", "Photo trop lourde")
        if not rid.startswith("perso-"):
            return self._err(409, "not_user", "Not an own recipe")
        if self.session is not None and self.session.get("recipeId") == rid:
            return self._err(409, "cooking", "Recipe is currently cooking")
        self.recipe_images[rid] = (raw, ctype)
        if self.waiting is not None and self.waiting.get("recipeId") == rid:
            self.waiting["hasImage"] = True
        return web.json_response({"ok": True, "revision": self.revision})

    async def _handle_set_recipe_notes(self, request: web.Request) -> web.Response:
        phone = self._authenticate(request)
        if phone is None:
            return self._err(401, "unauthorized", "Non appairé")
        if phone.read_only:
            return self._read_only_err()
        rid = request.match_info["recipe_id"]
        body = await request.json()
        self.recorded_requests.append((request.method, request.path, body))
        if set(body.keys()) != {"notes"} or not isinstance(body.get("notes"), str):
            return self._err(400, "bad_request", "Body must be notes")
        text = body["notes"].replace("\r\n", "\n").replace("\r", "\n").strip()
        if any(
            ch not in ("\n", "\t") and unicodedata.category(ch) == "Cc" for ch in text
        ):
            return self._err(400, "bad_request", "Control characters not allowed")
        if len(text) > 2000:
            return self._err(422, "too_long", "Notes too long")
        if not rid.startswith("perso-"):
            return self._err(409, "not_user", "Not an own recipe")
        if self.session is not None and self.session.get("recipeId") == rid:
            return self._err(409, "cooking", "Recipe is currently cooking")
        self.recipe_notes[rid] = text
        return web.json_response({"ok": True, "revision": self.revision})

    async def _handle_remove_waiting(self, request: web.Request) -> web.Response:
        phone = self._authenticate(request)
        if phone is None:
            return self._err(401, "unauthorized", "Non appairé")
        if phone.read_only:
            return self._read_only_err()
        self.recorded_requests.append((request.method, request.path, None))
        if self.waiting is None:
            return self._err(409, "no_waiting", "Aucune recette en attente")
        self.waiting = None
        self.can["removeWaiting"] = {"allowed": False, "code": "no_waiting", "reason": "Aucune"}
        rev = self.bump_revision()
        return web.json_response({"ok": True, "revision": rev})

    async def _handle_appearance(self, request: web.Request) -> web.Response:
        phone = self._authenticate(request)
        if phone is None:
            return self._err(401, "unauthorized", "Non appairé")
        if phone.read_only:
            return self._read_only_err()
        body = await request.json()
        self.recorded_requests.append((request.method, request.path, body))
        if "accent" in body:
            self.robot_accent = str(body["accent"])
        if "theme" in body:
            self.robot_theme = str(body["theme"])
        rev = self.bump_revision()
        return web.json_response({"ok": True, "revision": rev})

    async def _handle_rename_me(self, request: web.Request) -> web.Response:
        phone = self._authenticate(request)
        if phone is None:
            return self._err(401, "unauthorized", "Non appairé")
        if not self.supports_rename:
            return self._err(405, "method_not_allowed", "Method not allowed")
        body = await request.json()
        self.recorded_requests.append((request.method, request.path, body))
        name = " ".join(str(body.get("name", "")).split())[:24]
        phone.label = name
        self.bump_revision()
        return web.json_response(self._phone_wire(phone))

    async def _handle_forget(self, request: web.Request) -> web.Response:
        phone = self._authenticate(request)
        if phone is None:
            return self._err(401, "unauthorized", "Non appairé")
        self.phones.pop(phone.id, None)
        rev = self.bump_revision()
        return web.json_response({"ok": True, "revision": rev})
