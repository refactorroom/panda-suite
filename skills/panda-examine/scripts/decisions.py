"""Replay one explicit interview from stdin without writing project state."""

import json
import re
import sys


def distinct(pairs):
    row = dict(pairs)
    if len(row) != len(pairs):
        raise ValueError("duplicate key")
    return row


def replay(tree, events, adlc=False):
    if not isinstance(tree, list) or not tree or not isinstance(events, list) or type(adlc) is not bool:
        raise ValueError("expected ordered tree, replies and boolean adlc")
    nodes, children = {}, {}
    for row in tree:
        if not isinstance(row, dict) or not {"id", "question", "choices", "recommended", "reason"} <= row.keys():
            raise ValueError("incomplete decision")
        key, options, parent = row["id"], row["choices"], row.get("parent")
        if (not isinstance(key, str) or not re.fullmatch(r"[\w-]+", key)
                or key == "confirm" or key in nodes or not isinstance(options, list)
                or not 2 <= len(options) <= 3 or row["recommended"] not in options
                or any(not isinstance(s, str) or not s.strip() or s != s.strip() or "[Recommended]" in s
                       or len(s.splitlines()) != 1 for s in [row["question"], row["reason"], *options])
                or len({s.strip().casefold() for s in options}) != len(options)
                or not re.fullmatch(r"[^.!?。！？]+[.!?。！？]", row["reason"])):
            raise ValueError("invalid decision")
        if parent is not None:
            if (not isinstance(parent, list) or len(parent) != 2
                    or not isinstance(parent[0], str) or parent[0] not in nodes
                    or parent[1] not in nodes[parent[0]]["choices"]):
                raise ValueError("expected an earlier parent and enabling choice")
            children[parent[0]].append(key)
        nodes[key], children[key] = row, []

    answers, superseded, confirmed = {}, [], False

    def frontier():
        return [k for k, row in nodes.items() if k not in answers and (
            not (p := row.get("parent")) or answers.get(p[0]) == p[1]
        )][:3 if adlc else 6]

    for reply in events:
        pending = frontier()
        if not isinstance(reply, dict) or not reply:
            raise ValueError("missing reply")
        if reply.get("confirm") is True and len(reply) == 1 and not pending:
            confirmed = True
            continue
        changed = {k for k in reply if k in answers and answers[k] != reply[k]}
        invalid = set(changed)
        for k in nodes:
            if k in invalid:
                invalid.update(children[k])
        for k, choice in reply.items():
            if (k not in answers and k not in pending) or choice not in nodes[k]["choices"]:
                raise ValueError("inactive, unknown or unresolved choice")
            parent = nodes[k].get("parent")
            if parent and parent[0] in invalid:
                raise ValueError("recompute descendants after reversal")
        if changed:
            superseded.append({k: answers.pop(k) for k in nodes if k in answers and k in invalid})
        answers.update(reply)
        confirmed = False

    pending = []
    for i, key in enumerate(frontier(), 1):
        row = nodes[key]
        options = [s + (" [Recommended]" if s == row["recommended"] else "") for s in row["choices"]]
        text = f"{i}. {row['question']} {' / '.join(options)} — {row['reason']}"
        pending.append(dict(id=key, text=text))
    stage = "confirmed" if confirmed else "awaiting confirmation"
    if pending:
        stage = "round" if len(pending) >= 3 else "summary"
    return dict(stage=stage, pending=pending, answers=answers, children=children, superseded=superseded)


if __name__ == "__main__":
    print(json.dumps(replay(**json.load(sys.stdin, object_pairs_hook=distinct)), ensure_ascii=False))
