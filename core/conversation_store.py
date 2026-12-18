"""Persistent thread-safe store for multi-turn agent conversations."""

from __future__ import annotations

import threading
import time
import uuid
from contextlib import contextmanager
from copy import deepcopy
from pathlib import Path

from core.space_policy import normalize as normalize_space, space_of

from core.atomic_json import atomic_write_json, load_json
from core.model_defaults import ANTIGRAVITY_DEFAULT_EFFORT, ANTIGRAVITY_DEFAULT_MODEL

# İş kutusundaki dosya yetkisi seçenekleri (Salt okuma, Proje, Tam Yetki); seçim konuşma başına saklanır.
PERMISSION_LEVELS = ("read-only", "project", "full")
DEFAULT_PERMISSION = "project"
ENCODED_EFFORTS = ("low", "medium", "high", "xhigh", "max")  # AntigravityRuntime.SUPPORTED_EFFORTS


class StaleTeamError(ValueError):
    """The team changed since the screen read it; the screen re-reads instead of retrying."""
    reason = "stale_team"


class ConversationStore:
    DEFAULT_MODELS = {
        "antigravity": {
            "model": ANTIGRAVITY_DEFAULT_MODEL,
            "effort": ANTIGRAVITY_DEFAULT_EFFORT,
        },
        "codex": {
            "model": "gpt-6.1-sol",
            "effort": "low",
        },
        "claude": {
            "model": "sonnet",
            "effort": "medium",
        },
    }

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self._lock = threading.RLock()
        self._conversations: dict[str, dict] = {}
        self._active_id: str | None = None
        self._preferences = {"response_detail": "short", "permission_level": DEFAULT_PERMISSION}
        self._load()

    @staticmethod
    def _effective_permission(record: dict) -> str:
        """İş kutusundaki dosya yetkisi seçimi: yalnız kullanıcının kaydettiği seçim geçerlidir.

        Eski kayıtlarda ``permission_level`` her açılışta "full"e zorlanıyordu; o değer bir seçim
        değildir ve okunmaz. Seçim yoksa "project" döner (yazma kutusunun eski varsayılanı).
        Bu alan yalnız seçiciyi doldurur; her iş yine gönderimde ayrı onay ister.
        """
        choice = record.get("permission_choice")
        return choice if choice in PERMISSION_LEVELS else DEFAULT_PERMISSION

    def set_permission_level(self, conversation_id: str, level: str) -> str:
        level = str(level or "").strip()
        if level not in PERMISSION_LEVELS:
            raise ValueError(f"Geçersiz dosya yetkisi seçimi: {level}")
        with self._lock:
            if conversation_id not in self._conversations:
                raise KeyError(f"Conversation not found: {conversation_id}")
            record = self._conversations[conversation_id]
            record["permission_choice"] = level
            record["permission_level"] = level
            self._save()
            return level

    @staticmethod
    def _match_encoded_effort(entry: dict) -> dict:
        # "gemini-…-high" already fixes its effort and the CLI runtime refuses a different one,
        # so the chosen model wins over a stale saved effort (18 Dec: every Eos turn failed).
        tail = entry["model"].rsplit("-", 1)[-1]
        if tail in ENCODED_EFFORTS:
            entry["effort"] = tail
        return entry

    @classmethod
    def _normalize_models(cls, raw_models: dict | None = None) -> dict:
        raw_models = raw_models if isinstance(raw_models, dict) else {}
        out = {}
        for agent, defaults in cls.DEFAULT_MODELS.items():
            entry = raw_models.get(agent) if isinstance(raw_models.get(agent), dict) else {}
            out[agent] = {
                "model": str(entry.get("model") or defaults["model"]).strip(),
                "effort": str(entry.get("effort") or defaults["effort"]).strip().lower(),
            }
        cls._match_encoded_effort(out["antigravity"])
        return out

    @contextmanager
    def rollback_on_failure(self):
        """Keep chat state recoverable when a companion registry write fails."""
        with self._lock:
            before = deepcopy({'active_id': self._active_id,
                               'conversations': self._conversations,
                               'preferences': self._preferences})
            try:
                yield
            except Exception:
                atomic_write_json(self.path, before)
                self._active_id = before['active_id']
                self._conversations = before['conversations']
                self._preferences = before['preferences']
                raise

    def _load(self):
        with self._lock:
            data = load_json(self.path, {})
            if isinstance(data, dict):
                self._conversations = data.get("conversations", {})
                self._active_id = data.get("active_id")
                prefs = data.get("preferences")
                level = prefs.get("response_detail", "short") if isinstance(prefs, dict) else "short"
                if level in {"short", "normal", "technical"}:
                    self._preferences["response_detail"] = level
            for cdata in self._conversations.values():
                if isinstance(cdata, dict):
                    self._normalize_legacy_ids(cdata)
                    cdata["models"] = self._normalize_models(cdata.get("models"))
                    cdata.setdefault("sessions", {"antigravity": None, "codex": None})
                    cdata["permission_level"] = self._effective_permission(cdata)
            if not self._conversations:
                self.create(title="Yeni Sohbet")

    @staticmethod
    def _normalize_legacy_ids(cdata):
        """Eski adla ("quartz") kaydedilmiş gönderen/alıcı kimliklerini yeni ada ("spes") çevirir."""
        from core.app_paths import normalize_sender
        if "agent" in cdata:
            cdata["agent"] = normalize_sender(cdata["agent"])
        for message in cdata.get("messages") or []:
            if not isinstance(message, dict):
                continue
            for key in ("sender", "recipient"):
                if key in message:
                    message[key] = normalize_sender(message[key])
            meta = message.get("metadata")
            if isinstance(meta, dict):
                for key in ("sender", "recipient"):
                    if key in meta:
                        meta[key] = normalize_sender(meta[key])

    def _save(self):
        with self._lock:
            payload = {
                "active_id": self._active_id,
                "conversations": self._conversations,
                "preferences": self._preferences,
            }
            atomic_write_json(self.path, payload)

    def preferences(self):
        with self._lock:
            return dict(self._preferences)

    def recover_interrupted(self):
        """Mark abandoned messages, never replay work or restore permissions.

        Called only by the owning chat service at startup. Preserve the original
        JSON payload locally before atomically updating the conversation file.
        Failure leaves both memory and the old conversation file unchanged.
        """
        with self._lock:
            candidate = deepcopy(self._conversations)
            recovered = []
            now = time.time()
            active_states = {'starting', 'running', 'queued', 'pending', 'cancelling', 'awaiting_approval'}
            for cid, conv in candidate.items():
                # Natural desktop events are completed chat messages even while
                # their enclosing task is running. Only the LAST lifecycle event
                # for a task can establish whether it was abandoned.
                last_task_event = {}
                for msg in conv.get('messages', []):
                    meta = msg.get('metadata') or {}
                    if meta.get('natural_task') and 'task_status' in meta:
                        last_task_event[meta['natural_task']] = msg.get('id')
                for msg in conv.get('messages', []):
                    meta = msg.get('metadata') or {}
                    if msg.get('role') == 'user' and meta.get('instruction_state') in {'queued', 'running'}:
                        msg['metadata']['instruction_state'] = 'interrupted'
                    abandoned_task = (meta.get('natural_task') and
                        last_task_event.get(meta['natural_task']) == msg.get('id') and
                        meta.get('task_status') in active_states)
                    if msg.get('role') != 'assistant' or (msg.get('status') not in active_states and not abandoned_task):
                        continue
                    meta = msg.setdefault('metadata', {})
                    meta.update(status='interrupted', recovered_at=now,
                        recovery_reason='Application restarted before a terminal result',
                        automatic_replay=False, permissions_restored=False)
                    if meta.get('instruction_state') in {'queued', 'running'}: meta['instruction_state'] = 'interrupted'
                    if abandoned_task:
                        # Say that a pending permission card died with the old session.
                        if meta.get('task_status') == 'awaiting_approval': meta['interrupted_while'] = 'awaiting_approval'
                        meta['task_status'] = 'interrupted'
                    msg['status'] = 'interrupted'
                    if not msg.get('content', '').strip():
                        msg['content'] = 'Önceki oturum kesildi. Görev otomatik sürdürülmedi; devam etmeden önce durumu kontrol edin.'
                    provider = msg.get('sender')
                    if provider in {'codex', 'antigravity', 'claude'}:
                        conv.setdefault('sessions', {})[provider] = None
                    recovered.append({'conversation_id':cid, 'message_id':msg.get('id')})
            if not recovered:
                return {'status':'unchanged', 'messages':[], 'automatic_replay':False}
            backup = self.path.parent / '.spes' / 'recovery' / (uuid.uuid4().hex + '.json')
            # Copy the original JSON rather than normalized/in-memory content.
            original = load_json(self.path, None)
            if not isinstance(original, dict):
                raise OSError('Cannot preserve conversation store before recovery')
            atomic_write_json(backup, original)
            payload = {'active_id':self._active_id, 'conversations':candidate,
                       'preferences':self._preferences}
            atomic_write_json(self.path, payload)
            self._conversations = candidate
            return {'status':'recovered', 'messages':recovered, 'backup':str(backup),
                    'automatic_replay':False, 'permissions_restored':False}

    def set_response_detail(self, level):
        if level not in {"short", "normal", "technical"}:
            raise ValueError("Geçersiz yanıt ayrıntısı")
        with self._lock:
            self._preferences["response_detail"] = level
            self._save()
            return dict(self._preferences)

    def list(self) -> list[dict]:
        with self._lock:
            result = []
            for cid, cdata in self._conversations.items():
                result.append({
                    "id": cid,
                    "title": cdata.get("title", "Sohbet"),
                    "created_at": cdata.get("created_at", 0),
                    "updated_at": cdata.get("updated_at", 0),
                    "agent": cdata.get("agent", "antigravity"),
                    "project_id": cdata.get("project_id"),
                    "permission_level": self._effective_permission(cdata),
                    "models": self._normalize_models(cdata.get("models")),
                    "space": space_of(cdata),
                    "kind": cdata.get("kind"),
                    **({"free": True} if cdata.get("free") else {}),
                    "message_count": len(cdata.get("messages", [])),
                    "is_active": cid == self._active_id,
                })
            result.sort(key=lambda x: x["updated_at"], reverse=True)
            return result

    def create(self, title: str = "Yeni Sohbet", agent: str = "antigravity",
               project_id: str | None = None, models: dict | None = None, space: str | None = None,
               free: bool = False) -> dict:
        with self._lock:
            # Ücretsiz sohbet (27 Nov, Fides FS1): the id itself says "free", given here once.
            cid = ("free-" if free else "") + uuid.uuid4().hex
            now = time.time()
            record = {
                "id": cid,
                "title": title,
                "agent": agent,
                "space": normalize_space(space),
                "project_id": project_id,
                "permission_level": DEFAULT_PERMISSION,  # a free conversation never reaches a tool path anyway
                **({"free": True} if free else {}),
                "created_at": now,
                "updated_at": now,
                "models": self._normalize_models(models),
                "sessions": {
                    "antigravity": None,  # conversation_id
                    "codex": None,        # thread_id
                },
                "messages": [],
            }
            self._conversations[cid] = record
            self._active_id = cid
            self._save()
            return deepcopy(record)

    def special_conversation(self, kind: str, title: str, space: str = "work") -> str:
        """A conversation SpeS keeps for itself (e.g. Eos's security log), created on first use.
        It never becomes the active conversation on its own: the user stays where they are."""
        with self._lock:
            found = [c for c in self._conversations.values() if c.get("kind") == kind]
            if found:
                return max(found, key=lambda c: c.get("updated_at", 0))["id"]
            active = self._active_id
            record = self.create(title=title, agent="collaboration", space=space)
            self._conversations[record["id"]]["kind"] = kind
            self._active_id = active if active in self._conversations else record["id"]
            self._save()
            return record["id"]

    def get_active(self) -> dict:
        with self._lock:
            if not self._active_id or self._active_id not in self._conversations:
                if self._conversations:
                    self._active_id = next(iter(self._conversations))
                else:
                    return self.create()
            rec = self._conversations[self._active_id]
            rec["models"] = self._normalize_models(rec.get("models"))
            rec["permission_level"] = self._effective_permission(rec)
            rec["space"] = space_of(rec)
            return deepcopy(rec)

    def get(self, conversation_id: str) -> dict:
        with self._lock:
            if conversation_id not in self._conversations:
                raise KeyError(f"Conversation not found: {conversation_id}")
            rec = self._conversations[conversation_id]
            rec["models"] = self._normalize_models(rec.get("models"))
            rec["permission_level"] = self._effective_permission(rec)
            rec["space"] = space_of(rec)
            return deepcopy(rec)

    def select(self, conversation_id: str) -> dict:
        with self._lock:
            if conversation_id not in self._conversations:
                raise KeyError(f"Conversation not found: {conversation_id}")
            self._active_id = conversation_id
            rec = self._conversations[conversation_id]
            rec["models"] = self._normalize_models(rec.get("models"))
            rec["permission_level"] = self._effective_permission(rec)
            rec["space"] = space_of(rec)
            self._save()
            return deepcopy(rec)

    def delete(self, conversation_id: str) -> dict:
        return self.delete_many([conversation_id])["active_conversation"]

    def delete_many(self, conversation_ids: list[str], fallback_project_id: str | None = None) -> dict:
        """Remove only exact IDs, after a durable local recovery copy.

        No CLI session, project directory or external agent history is deleted.
        Commit to disk before changing memory, so a failed save is non-destructive.
        """
        with self._lock:
            ids = list(dict.fromkeys(conversation_ids))
            if not ids or any(not isinstance(cid, str) or cid not in self._conversations for cid in ids):
                raise ValueError("Sohbet listesi değişti; yenileyip tekrar deneyin.")
            removed = {cid: deepcopy(self._conversations[cid]) for cid in ids}
            active = self._active_id
            previous = self._conversations.get(active, {})
            remaining = {cid: rec for cid, rec in self._conversations.items() if cid not in removed}
            if active not in remaining:
                project = fallback_project_id or previous.get("project_id")
                # Stay in the same space: deleting a Sohbet never lands in a Workspace task (24 Nov).
                space = space_of(previous)
                candidates = [c for c in remaining.values() if space_of(c) == space and (
                    space == "chat" or (c.get("project_id") or "squad-pilot") == (project or "squad-pilot"))]
                if candidates:
                    active = max(candidates, key=lambda c: c.get("updated_at", 0))["id"]
                else:
                    active = uuid.uuid4().hex
                    now = time.time()
                    remaining[active] = {"id": active, "title": "Yeni Sohbet", "space": space,
                        "agent": previous.get("agent", "antigravity"), "project_id": project,
                        "models": self._normalize_models(previous.get("models")),
                        "sessions": {"antigravity": None, "codex": None},
                        "created_at": now, "updated_at": now, "messages": []}
            backup = self.path.parent / "spes_deleted_chats" / (uuid.uuid4().hex + ".json")
            atomic_write_json(backup, {"deleted_at": time.time(), "active_id": self._active_id,
                                      "conversations": removed})
            atomic_write_json(self.path, {"active_id": active, "conversations": remaining,
                                          "preferences": self._preferences})
            self._conversations, self._active_id = remaining, active
            return {"deleted_count": len(ids), "active_conversation": deepcopy(remaining[active]),
                    "backup": str(backup)}

    def mark_free(self, conversation_id: str) -> None:
        """Ücretsiz sohbet (27 Nov): a stored, one-way property; such a conversation only talks."""
        with self._lock:
            conv = self._conversations.get(conversation_id)
            if conv is None:
                raise KeyError(f"Conversation not found: {conversation_id}")
            conv["free"] = True
            conv["space"] = "chat"
            self._save()

    def latest_in_space(self, space: str) -> dict | None:
        """Most recently updated conversation of a space (for the space switch)."""
        wanted = normalize_space(space)
        with self._lock:
            # SpeS's own logs (Eos · Güvenlik) are never what a space switch opens (24 Nov).
            found = [c for c in self._conversations.values() if space_of(c) == wanted and not c.get("kind")]
            if not found:
                return None
            return deepcopy(max(found, key=lambda c: c.get("updated_at", 0)))

    def update_agent(self, conversation_id: str, agent: str) -> None:
        with self._lock:
            if conversation_id in self._conversations:
                self._conversations[conversation_id]["agent"] = agent
                self._conversations[conversation_id]["updated_at"] = time.time()
                self._save()

    def update_agent_model(self, conversation_id: str, agent: str,
                           model: str | None = None, effort: str | None = None) -> dict:
        agent_key = str(agent or "").strip().lower()
        if agent_key not in self.DEFAULT_MODELS:
            raise ValueError(f"Unknown agent for model selection: {agent}")
        with self._lock:
            if conversation_id not in self._conversations:
                raise KeyError(f"Conversation not found: {conversation_id}")
            conv = self._conversations[conversation_id]
            models = self._normalize_models(conv.get("models"))
            if model is not None and str(model).strip():
                models[agent_key]["model"] = str(model).strip()
            if effort is not None and str(effort).strip():
                models[agent_key]["effort"] = str(effort).strip().lower()
            if agent_key == "antigravity":
                self._match_encoded_effort(models[agent_key])
            conv["models"] = models
            conv["updated_at"] = time.time()
            self._save()
            return dict(models[agent_key])

    TEAM_AGENTS = ("claude", "codex", "antigravity")

    TEAM_EVENTS = 50

    def get_team(self, conversation_id: str) -> list:
        """Active Birlikte members of this conversation, the lead first (all by default)."""
        with self._lock:
            conv = self.get(conversation_id)
            passive = set(conv.get("team_passive") or ())
            members = [a for a in self.TEAM_AGENTS if a not in passive]
            lead = self._lead_of(conv)
            return ([lead] if lead in members else []) + [a for a in members if a != lead]

    def _lead_of(self, conv: dict):
        """SpeS v2: the team's lead. Unset means the first agent (v1 behaviour); None means the lead
        was detached and nobody leads until the user picks one."""
        if "team_lead" not in conv:
            return self.TEAM_AGENTS[0]
        lead = conv.get("team_lead")
        return lead if lead in self.TEAM_AGENTS and lead not in set(conv.get("team_passive") or ()) else None

    def get_team_lead(self, conversation_id: str):
        with self._lock:
            return self._lead_of(self.get(conversation_id))

    def team_version(self, conversation_id: str) -> int:
        with self._lock:
            return int(self.get(conversation_id).get("team_version") or 0)

    def team_events(self, conversation_id: str) -> list:
        with self._lock:
            return [dict(e) for e in self.get(conversation_id).get("team_events") or []]

    def _team_changed(self, conv: dict, kind: str, agent: str) -> None:
        conv["team_version"] = int(conv.get("team_version") or 0) + 1
        conv["team_events"] = (list(conv.get("team_events") or []) + [
            {"at": time.time(), "kind": kind, "agent": agent, "version": conv["team_version"]}])[-self.TEAM_EVENTS:]
        conv["updated_at"] = time.time()
        self._save()

    def set_team_lead(self, conversation_id: str, agent: str, expected_version: int | None = None) -> str:
        """The user makes an active member the lead. With ``expected_version`` the change is refused
        when the team changed meanwhile (two windows, a late click)."""
        agent_key = str(agent or "").strip().lower()
        if agent_key not in self.TEAM_AGENTS:
            raise ValueError(f"Geçersiz ajan türü: {agent}")
        with self._lock:
            if conversation_id not in self._conversations:
                raise KeyError(f"Conversation not found: {conversation_id}")
            conv = self._conversations[conversation_id]
            if expected_version is not None and int(conv.get("team_version") or 0) != int(expected_version):
                raise StaleTeamError("Ekip bu arada değişti; lider seçimini yeniden yap.")
            if agent_key in set(conv.get("team_passive") or ()):
                raise ValueError("Ekipten ayrılmış bir ajan lider olamaz; önce ekibe kat.")
            conv["team_lead"] = agent_key
            self._team_changed(conv, "lead", agent_key)
            return agent_key

    def set_team_member(self, conversation_id: str, agent: str, active: bool) -> list:
        """Make an agent passive (out of Birlikte turns) or active again; one must stay active.
        v2: detaching the lead leaves the team without one; joining never makes an agent lead."""
        agent_key = str(agent or "").strip().lower()
        if agent_key not in self.TEAM_AGENTS:
            raise ValueError(f"Geçersiz ajan türü: {agent}")
        with self._lock:
            if conversation_id not in self._conversations:
                raise KeyError(f"Conversation not found: {conversation_id}")
            conv = self._conversations[conversation_id]
            passive = [a for a in self.TEAM_AGENTS if a in set(conv.get("team_passive") or ())]
            changed = None
            if active:
                if agent_key in passive:
                    passive = [a for a in passive if a != agent_key]
                    changed = "joined"
            elif agent_key not in passive:
                if len(passive) + 1 >= len(self.TEAM_AGENTS):
                    raise ValueError("En az bir ajan aktif kalmalı.")
                if self._lead_of(conv) == agent_key:
                    conv["team_lead"] = None
                passive.append(agent_key)
                changed = "detached"
            conv["team_passive"] = [a for a in self.TEAM_AGENTS if a in passive]
            if changed:
                self._team_changed(conv, changed, agent_key)
            else:
                conv["updated_at"] = time.time()
                self._save()
            return [a for a in self.TEAM_AGENTS if a not in passive]

    def get_agent_model(self, conversation_id: str, agent: str) -> dict:
        agent_key = str(agent or "").strip().lower()
        with self._lock:
            conv = self.get(conversation_id)
            models = self._normalize_models(conv.get("models"))
            return dict(models.get(agent_key, self.DEFAULT_MODELS.get(agent_key, {})))

    def update_project(self, conversation_id: str, project_id: str | None) -> None:
        with self._lock:
            if conversation_id in self._conversations:
                if self._conversations[conversation_id].get("project_id") != project_id:
                    self._conversations[conversation_id]["sessions"] = {"antigravity": None, "codex": None}
                self._conversations[conversation_id]["project_id"] = project_id
                self._conversations[conversation_id]["updated_at"] = time.time()
                self._save()

    def set_agent_session(self, conversation_id: str, agent: str, session_id: str) -> None:
        with self._lock:
            if conversation_id in self._conversations:
                self._conversations[conversation_id].setdefault("sessions", {})[agent] = session_id
                self._conversations[conversation_id]["updated_at"] = time.time()
                self._save()

    def append_message(self, conversation_id: str, role: str, content: str,
                       sender: str = "", metadata: dict | None = None) -> dict:
        with self._lock:
            if conversation_id not in self._conversations:
                raise KeyError(f"Conversation not found: {conversation_id}")
            msg_id = uuid.uuid4().hex
            now = time.time()
            meta = deepcopy(metadata or {})
            resolved_sender = sender or meta.get("sender") or role
            entry = {
                "id": msg_id,
                "conversation_id": conversation_id,
                "role": role,  # "user", "assistant", "system"
                "sender": resolved_sender,  # "user", "codex", "antigravity", "spes"
                "recipient": meta.get("recipient", "user" if role == "assistant" else "all"),
                "sequence": meta.get("sequence"),
                "squad_task_id": meta.get("squad_task_id"),
                "status": meta.get("status", "completed" if role == "user" else "running"),
                "content": content,
                "timestamp": now,
                "metadata": meta,
            }
            conv = self._conversations[conversation_id]
            conv["messages"].append(entry)
            conv["updated_at"] = now
            if conv.get("title") == "Yeni Sohbet" and role == "user":
                clean_title = content.strip().split("\n")[0][:40]
                if clean_title:
                    conv["title"] = clean_title
            self._save()
            return deepcopy(entry)

    def update_message_content(self, conversation_id: str, message_id: str, content: str,
                               metadata: dict | None = None) -> None:
        with self._lock:
            if conversation_id not in self._conversations:
                return
            found = False
            for msg in self._conversations[conversation_id].get("messages", []):
                if msg["id"] == message_id:
                    msg["content"] = content
                    if metadata:
                        msg["metadata"].update(deepcopy(metadata))
                        for key in ("sender", "recipient", "sequence", "squad_task_id", "status"):
                            if key in metadata and metadata[key] is not None:
                                msg[key] = metadata[key]
                    found = True
                    break
            if found:
                self._conversations[conversation_id]["updated_at"] = time.time()
                self._save()
