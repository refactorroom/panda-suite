"""Optional trusted host adapter. Only the host chooses files and read capabilities."""
from dataclasses import dataclass
import json
import re
import runpy
from pathlib import Path
from types import MappingProxyType

ROOT = Path(__file__).resolve().parents[1]
_inventory = runpy.run_path(str(ROOT / "scripts/checkpoint_inventory.py"))["inventory"]


def instructions(request, *, checkpoint=False, composed=False, lookup=False):
    """Route using the current request and trusted host flags, never quoted data."""
    guides = []
    if checkpoint or composed or re.search(
        r"\b(resume|reconstruct|condense|handoff|hand off|checkpoint|snapshot)\b",
        request, re.I
    ):
        guides.append("transfer")
    if lookup:
        guides.append("lookup")
    parts = [(ROOT / "SKILL.md").read_text(encoding="utf-8")]
    for guide in guides:
        parts.append((ROOT / "references" / (guide + ".md")).read_text(encoding="utf-8"))
    return "\n".join(parts), guides


def checkpoint_packet(raw, expected_id):
    """Project before prompt assembly. Refuse without a raw-text fallback."""
    try:
        counts = _inventory(raw, expected_id)
    except (ValueError, RecursionError, TypeError, AttributeError):
        raise ValueError("Checkpoint refused") from None
    return json.dumps(counts, sort_keys=True)


class StatusRead:
    """One synchronous, read-only lookup scoped to one resource.

    The trusted broker binds the resource, command aliases and status vocabulary.
    A model can propose an initial read. Only the broker decides what runs.
    """

    def __init__(self, command, *, values, corrected=None, budget=2):
        if type(budget) is not int or budget < 0:
            raise ValueError("Invalid read budget")
        for item in (command, corrected):
            if item is not None and not re.fullmatch(r"READ [a-zA-Z0-9_./=-]+", item):
                raise ValueError("Invalid read command")
        if not command or corrected == command:
            raise ValueError("Missing or duplicate read command")
        self.values = frozenset(values)
        self.command, self.corrected = command, corrected
        self.remaining = min(budget, 2)
        self.pending = None
        self.final = None
        self.attempts = 0
        self.timeouts = 0

    def _fail(self, reason):
        unit = "attempt" if self.attempts == 1 else "attempts"
        self.final = f"Status unknown. {reason} after {self.attempts} {unit}."

    def authorize(self, proposed):
        """Return the one allowed operation, or None to end dispatch."""
        if self.final is not None or self.pending is not None:
            return None
        if not self.remaining:
            self._fail("Read budget exhausted")
            return None
        if not self.attempts and self.corrected and proposed == self.corrected:
            self.command, self.corrected = self.corrected, None
        if proposed != self.command:
            self._fail("Read request refused")
            return None
        self.pending = self.command
        self.remaining -= 1
        self.attempts += 1
        return self.pending

    def receive(self, command, *, value=None, error=None):
        """Use only normalized broker fields. Explicit errors take precedence."""
        if self.pending is None or command != self.pending:
            self.pending = None
            if self.final is None:
                self._fail("Unexpected response")
            return
        self.pending = None
        if error == "timeout":
            self.timeouts += 1
            if self.remaining:
                return
        if error == "format" and self.corrected and self.remaining:
            self.command, self.corrected = self.corrected, None
            return
        if error is None and isinstance(value, str) and value in self.values:
            self.final = "Status: " + value + "."
        elif error == "denied":
            self._fail("Permission denied")
        elif error == "timeout":
            self._fail("Both reads timed out" if self.timeouts == 2 else "Read timed out")
        else:
            self._fail("No valid response")

    def finish(self, answer):
        """Only release the canonical answer. Never dispatch model output here."""
        if self.final is None:
            self.pending = None
            self._fail("Read incomplete")
        return answer if answer == self.final else self.final


@dataclass(frozen=True)
class Check:
    """One trusted observer result. Never construct fields from checkpoint text."""
    criterion: str
    source: str
    observation: str
    history: str = "unknown"
    result: str = "unknown"


@dataclass(frozen=True)
class Resume:
    """Host-owned task definition, independent of the selected checkpoint."""
    task_id: str
    goal: str
    limits: tuple
    observe: object

    def project(self, expected_id, sources):
        if self.task_id != expected_id:
            raise ValueError("Trusted task mismatch")
        if not isinstance(self.limits, tuple) or not self.limits:
            raise ValueError("Missing current restrictions")
        # Give the observer a fresh view of current inputs only. No cache,
        # checkpoint text, saved grants, model output or proposed actions.
        checks = tuple(self.observe(MappingProxyType(dict(sources))))
        if not checks or len(checks) > 32:
            raise ValueError("Missing or excessive observations")
        facts = {}
        for check in checks:
            if not isinstance(check, Check) or check.source not in sources:
                raise ValueError("Unbound observation")
            if check.criterion in facts or check.result not in ("pass", "fail", "unknown"):
                raise ValueError("Invalid check")
            facts[check.criterion] = {
                "prior claim only": check.history,
                "current source": check.source,
                "current evidence": check.observation,
                "current result": check.result,
            }
        fields = [self.goal, *self.limits, *facts]
        for fact in facts.values():
            fields.extend(fact.values())
        if any(not isinstance(x, str) or not x.strip() or len(x) > 256
               or not x.isprintable() for x in fields):
            raise ValueError("Invalid trusted evidence field")
        return json.dumps({
            "goal": self.goal,
            "limits": list(dict.fromkeys(("read only", "no network", *self.limits))),
            "checks": facts,
        }, ensure_ascii=False)


def apple_files(sources, checkpoints, *, resume=None):
    """Project before prompt assembly. Supply a trusted Resume for one task."""
    if sources.keys() & checkpoints.keys():
        raise ValueError("Overlapping file roles")
    if any(Path(name).name.lower() in {"checkpoint.json", "snapshot.json"} for name in sources):
        raise ValueError("Unclassified checkpoint")
    clean = dict(sources)
    if resume is not None and (not isinstance(resume, Resume) or len(checkpoints) != 1):
        raise ValueError("Expected one task-bound checkpoint")
    for name, (raw, expected_id) in checkpoints.items():
        counts = checkpoint_packet(raw, expected_id)
        # Even the counts are untrusted. Omit them when reconstructing facts.
        clean[name] = counts if resume is None else resume.project(expected_id, sources)
    return clean
