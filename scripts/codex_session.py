"""Read-only Codex app-server integration for a verified standalone workspace.

The client must own all turn submissions on this thread. Never expose the
exception profile to an unattended client, resume, steer or concurrent writer.
"""

import json
from contextlib import contextmanager
from copy import deepcopy
from pathlib import Path

from .codex_guard import ROOT, profile


class Session:
    """Build a private config and bind every turn to current picker inputs."""

    def __init__(self, workspace, executable):
        self.repo = Path(workspace).resolve(strict=True)
        self.executable = Path(executable).resolve(strict=True)
        self.root = self.repo / ".agents/skills"
        self.catalog = json.loads((ROOT / "bin/public-catalog.json").read_bytes())
        self.config = self._config()

    def _config(self):
        config = profile(self.repo, self.executable, session=True)
        return config + "[features]\nomit_skill_descriptions = false\n"

    def turn(self, thread_id, inputs, listing):
        """Use fresh skills/list data and only a trusted user input array."""
        if not isinstance(thread_id, str) or not thread_id.strip():
            raise ValueError("missing thread")
        if listing.get("errors") != [] or self._config() != self.config:
            raise ValueError("session drift")
        for name in self.catalog:
            rows = [s for s in listing["skills"] if s["name"] == name]
            if (len(rows) != 1 or rows[0].get("enabled") is not True
                    or rows[0].get("path") != str(self.root / name / "SKILL.md")):
                raise ValueError("ambiguous discovery")
        bound = deepcopy(inputs)
        if not isinstance(bound, list) or not bound:
            raise ValueError("missing input")
        selected = None
        for item in bound:
            if not isinstance(item, dict):
                raise ValueError("invalid input")
            if item.get("type") == "text" and isinstance(item.get("text"), str):
                continue
            name = item.get("name")
            if (selected or not isinstance(name, str) or name not in self.catalog
                    or item != dict(type="skill", name=name,
                                    path=str(self.root / name / "SKILL.md"))):
                raise ValueError("ambiguous picker input")
            selected = name
        mode = selected if selected and self.catalog[selected]["mode"] == "user-only" else "panda"
        # Codex carries a profile forward when permissions is omitted.
        return dict(threadId=thread_id, input=bound, approvalPolicy="never",
                    permissions=mode)

    @contextmanager
    def permission_window(self, thread_id, inputs, listing, switch):
        """For a serial client, wait for thread/settings/updated before selection.

        switch sends thread/settings/update and returns the matching fresh event
        params. Start with panda active. Terminate the server on any failed reset.
        """
        params = self.turn(thread_id, inputs, listing)
        if params["permissions"] == "panda":
            yield params
            return

        def apply(mode):
            event = switch(thread_id, mode)
            settings = event.get("threadSettings", {})
            sandbox = settings.get("sandboxPolicy", {})
            if (event.get("threadId") != thread_id
                    or (settings.get("activePermissionProfile") or {}).get("id") != mode
                    or settings.get("approvalPolicy") != "never"
                    or sandbox.get("type") != "readOnly"
                    or sandbox.get("networkAccess") is not False):
                raise ValueError("unverified permission transition")

        try:
            apply(params["permissions"])
            yield params
        finally:
            apply("panda")

    @contextmanager
    def resumed_turn(self, connect, thread_id, inputs, model, provider):
        """Run one turn of an idle persisted thread in a fresh, exclusive server.

        The caller owns the private home and must stop the previous server first.
        Consume through turn/completed in this scope. Never retry a lost reply.
        """
        if not all(isinstance(v, str) and v.strip() for v in (thread_id, model, provider)):
            raise ValueError("missing resume pin")
        bound = deepcopy(inputs)
        cwd = str(self.repo)
        server = connect()
        try:
            def prepare():
                result = server.call("skills/list", dict(cwds=[cwd], forceReload=True))
                rows = result["data"]
                if len(rows) != 1 or rows[0].get("cwd") != cwd:
                    raise ValueError("unexpected discovery root")
                return self.turn(thread_id, bound, rows[0])

            loaded = server.call("thread/loaded/list", {})
            if loaded.get("data") != [] or loaded.get("nextCursor") is not None:
                raise ValueError("expected a fresh server")
            params = prepare()
            mode = params["permissions"]
            host = server.call("thread/resume", dict(
                threadId=thread_id, cwd=cwd, permissions=mode, approvalPolicy="never",
                model=model, modelProvider=provider, excludeTurns=True,
                config={"web_search": "disabled", "features.multi_agent": False},
            ))
            sandbox = host["sandbox"]
            if (host["thread"]["id"] != thread_id or host["cwd"] != cwd
                    or host["model"] != model or host["modelProvider"] != provider
                    or host["approvalPolicy"] != "never"
                    or (host.get("activePermissionProfile") or {}).get("id") != mode
                    or sandbox.get("type") != "readOnly"
                    or sandbox.get("networkAccess") is not False):
                raise ValueError("unverified thread resume")
            if prepare() != params:
                raise ValueError("changed selection")
            turn_id = server.call("turn/start", params)["turn"]["id"]
            if not isinstance(turn_id, str) or not turn_id:
                raise ValueError("missing turn ID")
            yield server, turn_id
        finally:
            server.close()
