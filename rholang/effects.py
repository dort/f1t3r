"""Process restart experiment for the two external effects in the single-turn probe.

Input is an already validated controller receipt. This journal only covers
workers sharing an intact directory. Losing that directory is a separate fault.
"""
from contextlib import contextmanager
import fcntl
import json
import os

from . import helpers
from .protocol import run_id


class Held(RuntimeError):
    """No second dispatch without independent evidence of the original outcome."""


class Journal:
    def __init__(self, directory, run):
        self.directory = directory
        self.run = run_id(run)
        self.path = directory / "effects.json"

    @contextmanager
    def _lock(self):
        # Replacing the journal changes its inode. Lock the stable parent instead.
        fd = os.open(self.directory, os.O_RDONLY | os.O_DIRECTORY)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            yield fd
        finally:
            os.close(fd)

    def _save(self, fd, effects):
        temporary = self.path.with_suffix(".tmp")
        with temporary.open("w", encoding="utf-8") as out:
            json.dump({"run": self.run, "effects": effects}, out, sort_keys=True)
            out.flush()
            os.fsync(out.fileno())
        os.replace(temporary, self.path)
        os.fsync(fd)

    def _read(self):
        state = json.loads(self.path.read_text(encoding="utf-8"))
        if state["run"] != self.run:
            raise ValueError("journal is for a different conversation")
        return state["effects"]

    def initialize(self):
        """Only the fresh-run driver calls this before submitting the installation."""
        with self._lock() as fd:
            if self.path.exists():
                raise FileExistsError(self.path)
            self._save(fd, {})

    def remember(self, record):
        """Store a grant before allowing a scan cursor to advance past it."""
        receipt = record["receipt"]
        kind = receipt["kind"]
        if receipt["run"] != self.run or kind not in ("Ask", "Run"):
            raise ValueError("not a permission for this run")
        # One model call and one send slot per run. A new deploy ID is not a
        # new permission to repeat either of these logical actions.
        grant = {"receipt": receipt, "deploy": record["deploy"]}
        with self._lock() as fd:
            effects = self._read()
            if kind in effects:
                if effects[kind]["grant"] != grant:
                    raise ValueError("conflicting evidence for one action")
                return
            if kind == "Run" and effects.get("Ask", {}).get("status") != "done":
                raise ValueError("send has no recorded model outcome")
            effects[kind] = {"grant": grant, "status": "ready"}
            self._save(fd, effects)

    def pending(self):
        return [name for name, entry in self._read().items() if entry["status"] != "done"]

    def resolve(self, kind, handler):
        """Dispatch once or consult the original logs after an interruption."""
        with self._lock() as fd:
            effects = self._read()
            entry = effects[kind]
            grant = entry["grant"]
            if entry["status"] == "done":
                return entry["result"]
            if kind == "Ask":
                log, verify = self.directory / "provider.jsonl", helpers.verify_provider
            elif kind == "Run":
                log, verify = self.directory / "inbox.jsonl", helpers.verify_inbox
            else:
                raise ValueError("unknown action")
            if entry["status"] == "ready":
                if log.exists():
                    raise Held("unexpected prior evidence for an undispatched action")
                entry["status"] = "dispatching"
                self._save(fd, effects)
                # A stop here is deliberately ambiguous, even if the call never left.
                if kind == "Ask":
                    helpers.ask(handler, log, grant["deploy"], grant["receipt"])
                else:
                    helpers.send(log, grant["deploy"], grant["receipt"])
            elif entry["status"] != "dispatching":
                raise ValueError("unrecognized action state")
            try:
                result = verify(self.directory, self.run, grant["deploy"])
            except (OSError, ValueError, KeyError, TypeError) as exc:
                raise Held(f"{kind} outcome unknown, preserve the original grant") from exc
            entry.update(status="done", result=result)
            self._save(fd, effects)
            return result
