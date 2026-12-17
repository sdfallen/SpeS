"""Who may open a sub-task in a long job, and with how much permission (SpeS v2, 17 Dec 2026).

DNP review (Fatum + Fides): a child never gets more than its parent. The rule lives here, in the
host, not in a prompt: a model can ask for anything, SpeS only grants the intersection of the
parent's permission, the agent's ceiling and the job's project folder. Unknown or damaged values
count as the narrowest level (fail closed).
"""
import os
from pathlib import Path

PERMISSIONS = ("read-only", "project", "full")
_RANK = {level: index for index, level in enumerate(PERMISSIONS)}


class TaskPolicyError(ValueError):
    def __init__(self, reason: str, message: str):
        super().__init__(message)
        self.reason = reason


def normalize(level) -> str:
    return level if level in _RANK else "read-only"


def agent_ceiling(agent: str) -> str:
    """The broadest permission an agent can run with; only SpeS's team writers are known."""
    from core.long_job import WRITER_ORDER
    if agent in WRITER_ORDER:
        return "full"
    raise TaskPolicyError("unknown_agent", f"'{agent}' SpeS ekibinde bir ajan değil; görev verilemez.")


def resolve_permission(parent: str, requested: str | None, ceiling: str) -> str:
    """The child's permission: inherited = the narrower of parent and ceiling; an explicit
    request may only narrow, never widen."""
    parent, ceiling = normalize(parent), normalize(ceiling)
    allowed = min(parent, ceiling, key=_RANK.__getitem__)
    if requested is None or requested == "inherit":
        return allowed
    requested = normalize(requested)
    if _RANK[requested] > _RANK[parent]:
        raise TaskPolicyError("escalation_denied",
                              f"Alt görev üst görevden geniş yetki isteyemez ({requested} > {parent}).")
    if _RANK[requested] > _RANK[ceiling]:
        raise TaskPolicyError("capability_denied",
                              f"Bu ajan {requested} yetkisiyle çalışamaz (en çok {ceiling}).")
    return requested


def check_scope(project_path: str, target: str | None) -> None:
    """A sub-task may only point inside the job's own project folder."""
    if target is None:
        return
    root = os.path.normcase(str(Path(project_path).resolve(strict=False)))
    path = os.path.normcase(str(Path(target).resolve(strict=False)))
    try:
        inside = os.path.commonpath([root, path]) == root
    except ValueError:  # another drive
        inside = False
    if not inside:
        raise TaskPolicyError("outside_scope", "Alt görev işin proje klasörünün dışına çıkamaz.")


def may_spawn(role: str) -> None:
    if role != "lead":
        raise TaskPolicyError("not_lead", "Yalnız lider yeni alt görev açabilir.")
