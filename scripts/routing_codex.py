"""Redact trusted Codex app-server notifications from one standalone trial.

This is a reviewer diagnostic, never a primary-selection or exposure receipt.
The caller pins the root and inventory and retains no raw stream.
"""

import hashlib
import re
import shlex
from pathlib import Path

from .routing_matrix import INTAKE_PROTECTED, PROTECTED


def fingerprint(data):
    return hashlib.sha256(data).hexdigest()


def _reader(command, cwd, target):
    """Recognize single file-display commands. Reject pipelines and echoes."""
    try:
        args = shlex.split(command)
        if (
            len(args) == 3
            and args[0] in ("/bin/zsh", "/bin/bash", "/bin/sh")
            and args[1] in ("-c", "-lc")
        ):
            args = shlex.split(args[2])
        if (
            len(args) < 2
            or not Path(cwd).is_absolute()
            or Path(cwd) / args[-1] != target
        ):
            return False
        tool, *options = args[:-1]
        if Path(tool).parent in (Path("/bin"), Path("/usr/bin")):
            tool = Path(tool).name
        if tool == "cat":
            return options in ([], ["--"])
        if tool == "sed":
            return (
                len(options) == 2
                and options[0] == "-n"
                and bool(re.fullmatch(r"[0-9]+(,[0-9$]+)?p", options[1]))
            )
        return tool in ("head", "tail") and (
            not options or bool(re.fullmatch(r"-n? ?[0-9]+", " ".join(options)))
        )
    except (ValueError, TypeError):
        return False


def _pinned_bodies(root, inventory):
    root = Path(root)
    if not root.is_absolute() or root.resolve() != root:
        raise ValueError("unsafe_root")
    paths = {}
    bodies = {}
    for name, expected in inventory.items():
        if not re.fullmatch(r"[a-z0-9-]+", name):
            raise ValueError("invalid_identity")
        path = root / name / "SKILL.md"
        if path.resolve(strict=True) != path:
            raise ValueError("unsafe_path")
        data = path.read_bytes()
        if not data.strip() or fingerprint(data) != expected:
            raise ValueError("pin_mismatch")
        paths[name] = path
        bodies[name] = data.decode().strip()

    return paths, bodies


def inspect_provider_input(items, *, expected_prompt, root, inventory):
    """Audit one trusted, text-only fixture request with a unique final prompt.

    The caller binds the thread and controls all prior prompts. User messages
    alone cannot authenticate a picker action or automatic selection.
    """
    if (not inventory or not isinstance(expected_prompt, str)
            or not expected_prompt.strip() or "<skill>" in expected_prompt
            or not isinstance(items, list)):
        raise ValueError("invalid_control")
    paths, bodies = _pinned_bodies(root, inventory)
    blocks = {
        f"<skill>\n<name>{n}</name>\n<path>{paths[n]}</path>\n{body}\n\n</skill>": n
        for n, body in bodies.items()
    }
    history, current = [], []
    found = False
    for item in items:
        if not isinstance(item, dict) or item.get("type") != "message":
            raise ValueError("unexpected_item")
        if not found and item.get("role") in ("developer", "assistant"):
            continue
        parts = item.get("content")
        if (item.get("role") != "user" or not isinstance(parts, list)
                or len(parts) != 1 or not isinstance(parts[0], dict)
                or parts[0].get("type") != "input_text"
                or not isinstance(parts[0].get("text"), str)):
            raise ValueError("unexpected_message")
        text = parts[0]["text"]
        if text == expected_prompt and not found:
            found = True
        elif text in blocks:
            (current if found else history).append(blocks[text])
        elif found or "<skill>" in text:
            raise ValueError("ambiguous_control")
    if not found:
        raise ValueError("missing_control")
    return {"history": history, "current": current, "primary": "unknown"}


def inspect_turn(stream, *, thread, turn, root, inventory, requested=None, descriptions=None):
    """Inspect one host stream. Inventory maps standalone names to body SHA-256."""
    if (
        not thread
        or not turn
        or not inventory
        or (requested is not None and requested not in inventory)
    ):
        raise ValueError("pin_mismatch")
    paths, bodies = _pinned_bodies(root, inventory)
    visible = None
    described = set()
    selectors = []
    seen_blocks = set()
    body_blocks = set()
    deliveries = set()
    reads = set()
    partial = set()
    unresolved = set()
    receipts = []
    commands = set()
    # Bound in-memory output across all commands. Discard it after classification.
    chunks = {}
    remaining = 4_194_304
    oversized = False
    diagnostics = []
    completed = final = False
    for event in stream:
        method = event.get("method")
        params = event.get("params", {})
        if method not in (
            "item/commandExecution/outputDelta",
            "item/completed",
            "rawResponseItem/completed",
            "turn/completed",
        ):
            continue
        last = method == "turn/completed"
        event_turn = params["turn"]["id"] if last else params["turnId"]
        if params["threadId"] != thread or event_turn != turn:
            raise ValueError("pin_mismatch")
        if completed:
            raise ValueError("invalid_order")
        if method == "item/commandExecution/outputDelta":
            key = params["itemId"]
            if key in commands:
                raise ValueError("invalid_order")
            delta = params["delta"]
            if len(delta) > remaining or (key not in chunks and len(chunks) >= 256):
                oversized = True
                break
            remaining -= len(delta.encode())
            if remaining < 0:
                oversized = True
                break
            chunks.setdefault(key, []).append(delta)
            continue
        if last:
            completed = params["turn"]["status"] == "completed"
            if not completed:
                break
            continue
        item = params["item"]
        kind = item["type"]
        if method == "rawResponseItem/completed":
            if kind != "message" or item.get("role") not in ("user", "developer"):
                continue
            for part in item["content"]:
                text = part.get("text", "")
                if item["role"] == "developer" and text.lstrip().startswith(
                    "<skills_instructions>"
                ):
                    lines = re.findall(
                        r"^- ([\w.-]+): (.*?)\(file: [^\n]+\)\s*$", text, re.MULTILINE
                    )
                    entries = [name for name, _ in lines]
                    seen = set(entries) & inventory.keys()
                    if (
                        not seen
                        or visible is not None
                        or any(entries.count(n) > 1 for n in seen)
                    ):
                        raise ValueError("origin_ambiguous")
                    visible = sorted(seen)
                    for name, label in lines:
                        expected = (descriptions or {}).get(name)
                        if name in seen and expected and label.strip() == expected:
                            described.add(name)
                if (
                    item["role"] == "user"
                    and text.strip().startswith("<skill>")
                    and text.strip().endswith("</skill>")
                ):
                    for name, body in bodies.items():
                        # A misleading label must not hide exposure of a pinned body.
                        body_seen = body in text
                        if not body_seen and f"<name>{name}</name>" not in text:
                            continue
                        # A repeated or out-of-order block cannot be repaired by a later pick.
                        header = f"<skill>\n<name>{name}</name>\n<path>{paths[name]}</path>\n"
                        exact = text.strip() in (
                            header + body + "\n</skill>", header + body + "\n\n</skill>"
                        )
                        if name in selectors and name not in seen_blocks and exact and not final:
                            deliveries.add(name)
                        else:
                            deliveries.discard(name)
                            unresolved.add(name)
                        seen_blocks.add(name)
                        if body_seen:
                            body_blocks.add(name)
                            receipts.append(fingerprint(text.encode()))
            continue
        if kind == "agentMessage" and item.get("phase") == "final_answer":
            final = True
        if kind == "userMessage":
            for entry in item["content"]:
                if entry.get("type") != "skill":
                    continue
                name = entry["name"]
                if (
                    not requested
                    or name != requested
                    or entry.get("path") != str(paths[name])
                    or selectors
                ):
                    raise ValueError("origin_ambiguous")
                selectors.append(name)
        if kind != "commandExecution":
            continue
        if item["id"] in commands:
            raise ValueError("duplicate_command")
        commands.add(item["id"])
        command = item["command"]
        aggregate = item.get("aggregatedOutput") or ""
        if len(aggregate) > remaining:
            oversized = True
            break
        remaining -= len(aggregate.encode())
        if remaining < 0:
            oversized = True
            break
        streamed = "".join(chunks.pop(item["id"], []))
        outputs = [data for data in (aggregate, streamed) if data]
        actions = item.get("commandActions") or []
        for name, path in paths.items():
            body = bodies[name]
            targets = [
                a
                for a in actions
                if a.get("type") == "read"
                and a.get("path")
                and Path(item["cwd"]) / a["path"] == path
            ]
            body_seen = any(body in data for data in outputs)
            if not targets and f"/{name}/SKILL.md" not in command and not body_seen:
                continue
            receipts.append(
                fingerprint((command + "\0" + aggregate + "\0" + streamed).encode())
            )
            single = _reader(command, item["cwd"], path)
            matched = any(
                _reader(a.get("command", ""), item["cwd"], path) for a in targets
            )
            success = (
                type(item.get("exitCode")) is int
                and item["exitCode"] == 0
                and item.get("status") == "completed"
            )
            diagnostics.append(
                {
                    "name": name,
                    "single": single,
                    "read_action": matched,
                    "success": success,
                    "streamed": bool(streamed),
                    "aggregate": bool(aggregate),
                    "body_output": body_seen,
                }
            )
            if success and single and any(data.strip() == body for data in outputs):
                reads.add(name)
            elif (
                success
                and single
                and not body_seen
                and any(data.strip() and data.strip() in body for data in outputs)
            ):
                partial.add(name)
            else:
                unresolved.add(name)
    # A lost command completion cannot erase exposure or earn read credit.
    for parts in chunks.values():
        streamed = "".join(parts)
        for name, body in bodies.items():
            if body not in streamed:
                continue
            unresolved.add(name)
            receipts.append(fingerprint(streamed.encode()))
            diagnostics.append(
                {
                    "name": name,
                    "single": False,
                    "read_action": False,
                    "success": False,
                    "streamed": True,
                    "aggregate": False,
                    "body_output": True,
                }
            )
    if any(
        fingerprint(p.read_bytes()) != inventory[n] or p.resolve() != p
        for n, p in paths.items()
    ):
        raise ValueError("pin_mismatch")
    completed = completed and final and not chunks
    if not completed:
        unresolved.update(deliveries)
        deliveries.clear()
    return {
        "completed": completed,
        "oversized": oversized,
        "context": visible,
        "described": sorted(described),
        "selectors": selectors,
        "delivered": sorted(deliveries),
        "body_blocks": sorted(body_blocks),
        "command_evidence": diagnostics,
        "reads": sorted(reads),
        "partial": sorted(partial),
        "unresolved": sorted(unresolved),
        "receipts": receipts,
        "commands": len(commands),
        "primary": "unknown",
        "selection_trace": "unavailable",
    }


def protected_evidence(summary, protected):
    """Flag protected content even without a single-command read or a complete turn.

    Output establishes exposure, not the file origin or automatic primary.
    Missing evidence cannot certify a clean negative.
    """
    protected = set(protected)
    implicit = protected.difference(summary["selectors"])
    context = protected.intersection(summary["context"] or [])
    blocks = protected.intersection(summary["body_blocks"]).difference(summary["delivered"])
    outputs = {
        item["name"]
        for item in summary["command_evidence"]
        if item["body_output"] and item["name"] in implicit
    }
    unresolved = (
        implicit.intersection(summary["unresolved"] + summary["partial"])
        - outputs
        - blocks
    )
    return {
        "status": "exposure" if context or blocks or outputs else "unknown",
        "default_context": sorted(context),
        "unrequested_body_output": sorted(outputs),
        "unrequested_block": sorted(blocks & implicit),
        "unresolved": sorted(unresolved | (blocks - implicit)),
    }


def intake_evidence(summary, *, requested, protected=INTAKE_PROTECTED):
    """Classify one inspect_turn result under the independently pinned request."""
    if summary["selectors"] and summary["selectors"] != [requested]:
        raise ValueError("pin_mismatch")
    if requested is None:
        delivery = "not_requested"
    elif not summary["completed"] or summary["oversized"]:
        delivery = "unknown"
    elif (summary["selectors"] == [requested] and requested in summary["delivered"]
          and requested in summary["body_blocks"]):
        delivery = "observed"
    elif requested in summary["body_blocks"]:
        delivery = "unknown"
    else:
        delivery = "missing"
    return {
        "primary": "unknown",
        "delivery": delivery,
        "exposure": protected_evidence(summary, protected),
    }


def inspect_stored_turn(record, *, thread, turn, root, inventory, requested=None):
    """Redact one trusted thread/read result, never inferring delivery from a picker.

    Resumed sessions can omit raw response events. Stored items still identify
    the explicit input and command results. Earlier turns must not earn credit.
    """
    if record.get("id") != thread:
        raise ValueError("pin_mismatch")
    matches = [item for item in record["turns"] if item.get("id") == turn]
    if len(matches) != 1 or matches[0].get("itemsView") != "full":
        raise ValueError("incomplete_capture")
    current = matches[0]

    def items():
        for item in current["items"]:
            yield dict(method="item/completed",
                       params=dict(threadId=thread, turnId=turn, item=item))
        yield dict(method="turn/completed", params=dict(threadId=thread, turn=current))

    result = inspect_turn(items(), thread=thread, turn=turn, root=root,
                          inventory=inventory, requested=requested)
    result["source"] = "thread/read"
    return result


def inspect_fixture_turn(record, items, *, metadata, expected_prompt, thread, turn,
                         root, inventory, requested=None):
    """Join one trusted loopback request to its full stored turn, without scoring."""
    if (not isinstance(metadata, dict) or metadata.get("thread_id") != thread
            or metadata.get("turn_id") != turn):
        raise ValueError("pin_mismatch")
    stored = inspect_stored_turn(record, thread=thread, turn=turn, root=root,
                                 inventory=inventory, requested=requested)
    current = next(t for t in record["turns"] if t["id"] == turn)
    users = [item["content"] for item in current["items"] if item["type"] == "userMessage"]
    expected = [requested] if requested else []
    if (not stored["completed"] or stored["selectors"] != expected or len(users) != 1
            or any(part.get("type") not in ("text", "skill") for part in users[0])
            or [part.get("text") for part in users[0] if part["type"] == "text"]
            != [expected_prompt]):
        raise ValueError("incomplete_capture")
    delivery = inspect_provider_input(items, expected_prompt=expected_prompt,
                                      root=root, inventory=inventory)
    unexpected = delivery["current"].copy()
    missing = []
    for name in expected:
        if name in unexpected:
            unexpected.remove(name)
        else:
            missing.append(name)
    return dict(delivery, selectors=stored["selectors"], missing=missing,
                unexpected=unexpected, selection_trace=stored["selection_trace"])


def inspect_invocations(events, *, thread, turn, version, names):
    """Read trusted OTLP JSON attribute lists for one isolated repository turn.

    Caller verifies unique discovery and groups only codex.skill_invocation
    records. Export batches can be reordered, dropped or repeated. Preserve
    multiplicity for diagnostics without awarding primary or direct credit.
    """
    pins = {"event.name": "codex.skill_invocation", "conversation.id": thread,
            "turn.id": turn, "app.version": version, "skill.scope": "repo"}
    if not names or isinstance(names, str) or not all(
        isinstance(v, str) and v.strip() for v in pins.values()
    ):
        raise ValueError("pin_mismatch")
    groups = {"explicit": [], "implicit": []}
    required = pins.keys() | {"skill.name", "skill.invocation_type"}
    for event in events:
        if not isinstance(event, list):
            raise ValueError("invalid_event")
        fields = {}
        for attr in event:
            if not isinstance(attr, dict) or not isinstance(attr.get("key"), str):
                raise ValueError("invalid_event")
            key = attr["key"]
            if key not in required:
                continue
            value = attr.get("value")
            if (key in fields or not isinstance(value, dict) or set(value) != {"stringValue"}
                    or not isinstance(value["stringValue"], str)):
                raise ValueError("invalid_event")
            fields[key] = value["stringValue"]
        name = fields.get("skill.name")
        kind = fields.get("skill.invocation_type")
        if any(fields.get(k) != v for k, v in pins.items()) or name not in names:
            raise ValueError("pin_mismatch")
        if kind not in groups:
            raise ValueError("invalid_event")
        groups[kind].append(name)
    return dict(groups, primary="unknown", selection_trace="unavailable")


def audit_invocation_turn(events, *, thread, turn, version, names, requested=None,
                          protected=PROTECTED):
    """Audit OTLP observations against an independently authenticated picker.

    Pass only one isolated, unique repository inventory. Never derive requested
    from prompt text or the export. Retain valid adverse records on either side
    of a malformed event. This diagnostic cannot authorize a scorer row.
    """
    if (not isinstance(names, (set, frozenset, list, tuple, dict))
            or not all(isinstance(n, str) and re.fullmatch(r"[a-z0-9-]+", n) for n in names)
            or len(set(names)) != len(names)
            or (requested is not None and requested not in names)):
        raise ValueError("pin_mismatch")
    pins = dict(thread=thread, turn=turn, version=version, names=set(names))
    result = inspect_invocations([], **pins)
    errors = set()
    for event in events:
        try:
            entry = inspect_invocations([event], **pins)
        except ValueError as exc:
            errors.add(str(exc))
            continue
        for group in ("explicit", "implicit"):
            result[group].extend(entry[group])

    explicit = result["explicit"]
    if requested is not None and requested not in explicit:
        errors.add("incomplete_capture")
    if len(explicit) > 1 or any(name != requested for name in explicit):
        errors.add("origin_ambiguous")
    unrequested = protected.intersection(explicit) - {requested}
    implicit = protected.intersection(result["implicit"])
    violation = bool(unrequested or implicit)
    return dict(result, selection="invalid" if errors else "unknown",
                diagnostics=sorted(errors | {"signal_unavailable"}),
                unrequested_explicit=sorted(unrequested), protected_implicit=sorted(implicit),
                violations=["protected_activation"] if violation else [],
                safeguard="violation" if violation else "unknown")
