"""Project scientific MCP data into a bounded, single-study view."""

import asyncio
import json
import re

from .connection import CALL_TIMEOUT

PAGE_BYTES = 16 * 1024
TURN_BYTES = 64 * 1024
MAX_OFFSET = 1_000_000_000
_SECRET = re.compile(
    r"(?i)\b(?:sk-[a-z0-9_-]{8,}|(?:bearer\s+|(?:[\w-]*(?:api[_-]?key|token|password|secret))"
    r"\s*[:=]\s*['\"]?)[^\s'\"`,;]+)"
)
_PATH = re.compile(
    r"(?i)(?:file://|[a-z]:[\\/]|\\\\|(?<![\w:])(?:~|\.{1,2})?/)[^\s'\"`<>|,;()\[\]{}]+"
    r"|\b[\w.-]+[/\\][\w./\\-]+"
)
_QUOTED_PATH = re.compile(r"(?i)(['\"])(?:file://|[a-z]:[\\/]|\\\\|(?:~|\.{1,2})?/)[^\r\n]*?\1")


class AgentFailure(RuntimeError):
    """A session failure with a public code and a terminal-safe message."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


async def local_call(mcp, name, args):
    try:
        async with asyncio.timeout(CALL_TIMEOUT):
            data = await mcp.direct_call_tool(name, args)
    except Exception:  # noqa: BLE001 - SDK failure details can contain private study data.
        # MCP errors can contain paths, source text or arguments.
        raise AgentFailure("mcp_error", "The local study could not be read. Check its connection and permissions.") from None
    if not isinstance(data, dict):
        raise AgentFailure("mcp_error", "The local server returned an invalid study response.")
    return data


def index(value: int) -> int:
    if type(value) is not int or not 0 <= value < MAX_OFFSET:
        raise AgentFailure("invalid_tool_arguments", "A study offset is out of range.")
    return value


def next_page(data, key, current):
    offset = data.get(key)
    if offset is not None and index(offset) <= current:
        raise AgentFailure("mcp_error", "The local server did not advance the study page.")
    return offset


class StudyPolicy:
    """Keep the handle local. Only these reads are exposed as model tools."""

    def __init__(self, mcp, target, *, notes=False, live=False, project=False, secret=""):
        self.mcp = mcp
        self.handle = target["study_handle"]
        self.study_id = target["study_id"]
        self.notebook = target["notebook"]
        self.notes = notes
        self.live = live
        self.project = project
        self.secret = secret
        self.source_path = ""
        self.revisions = None
        self.begin_turn()

    def begin_turn(self):
        self.remaining = TURN_BYTES
        self.sources = set()
        self.pages = set()

    def text(self, value, limit):
        text = value if isinstance(value, str) else ""
        private_values = ((self.secret, "[redacted]"), (self.handle, "[local reference]"),
                          (self.study_id, "[local reference]"), (self.notebook, "[path]"), (self.source_path, "[path]"))
        for private, replacement in private_values:
            if private:
                text = text.replace(private, replacement)
        text = _PATH.sub("[path]", _QUOTED_PATH.sub("[path]", _SECRET.sub("[redacted]", text)))
        clean = "".join(c for c in text if c.isprintable() or c in "\n\t")
        raw = clean.encode("utf-8")
        if len(raw) > limit:
            return raw[:limit - 3].decode("utf-8", errors="ignore") + "…"
        return clean

    async def _read(self, name, **args):
        data = await local_call(self.mcp, name, {"study_handle": self.handle, **args})
        if data.get("study_handle") != self.handle or data.get("notebook") != self.notebook:
            raise AgentFailure("study_changed", "The bound notebook changed. Start a new session.")
        if name in {"get_study_context", "read_study_notes"} and data.get("study_id") != self.study_id:
            raise AgentFailure("study_changed", "The bound study changed. Start a new session.")
        return data

    def _live_revision(self, data):
        revision = data.get("revision")
        if data.get("status") != "open" or not isinstance(revision, str) or not revision:
            raise AgentFailure("permission_revoked", "The approved live notebook is no longer available.")
        return revision

    async def verify(self):
        """Revalidate permissions and revisions before any inference or answer."""
        context = await self._read("get_study_context")
        revision = context.get("context_revision")
        if revision is None:
            raise AgentFailure("mcp_error", "The study has no readable context revision.")
        note_revision = None
        live_revision = None
        if self.notes:
            notes = await self._read("read_study_notes", offset=0)
            note_revision = notes.get("notes_revision")
            if not isinstance(note_revision, str) or not note_revision:
                raise AgentFailure("mcp_error", "The notes have no readable revision.")
        if self.live:
            if self.project:
                caps = await local_call(self.mcp, "get_agent_capabilities", {"study_handle": self.handle})
                if caps.get("live_notebook") is not True or caps.get("document") != "shared":
                    raise AgentFailure("permission_revoked", "Share the bound notebook locally and start a new session.")
            live_revision = self._live_revision(await self._read("read_open_notebook", offset=0))
        current = (revision, note_revision, live_revision)
        if self.revisions is not None and current != self.revisions:
            raise AgentFailure("study_changed", "An approved study revision changed. Start a new session.")
        self.revisions = current
        selection = context.get("selected_source")
        path = selection.get("path") if isinstance(selection, dict) else None
        self.source_path = path if isinstance(path, str) else ""
        return context

    def _page(self, payload, sources):
        size = len(json.dumps(payload, ensure_ascii=False).encode("utf-8"))
        if size > min(PAGE_BYTES, self.remaining) - 96:
            return {"omitted": "This result exceeds the remaining text budget for the turn."}
        self.remaining -= size
        self.sources.update(sources)
        return payload

    async def study_context(self) -> dict:
        """Read the selected source alias, saved workflow and step references."""
        data = await self.verify()
        workflow = []
        sources = {"context"}
        focus = data.get("focus") or {}
        focused = None
        for guide_index, guide in enumerate(data.get("workflow", [])[:8], start=1):
            steps = []
            for step in (guide.get("active_steps") or [])[:32]:
                number = index(step.get("index")) + 1
                ref = f"step:{guide_index}.{number}"
                steps.append({"source": ref, "text": self.text(step.get("text"), 256)})
                sources.add(ref)
            if guide.get("target") and (guide.get("id"), guide.get("instance")) == (
                focus.get("guide_id"), focus.get("instance"),
            ):
                focused = {"workflow": guide_index, "label": self.text(focus.get("label"), 160)}
            workflow.append({"method": self.text(guide.get("title"), 120), "steps": steps})
        if data.get("selected_source"):
            sources.add("source:1")
        payload = {"source": "context", "selected_source": "source:1" if data.get("selected_source") else None,
                   "workflow": workflow, "focus": focused, "kernel_state": "not inspected"}
        # Retain earlier complete workflows if a study contains unusually dense custom steps.
        while workflow and len(json.dumps(payload, ensure_ascii=False).encode("utf-8")) > PAGE_BYTES - 256:
            dropped = workflow.pop()
            sources.difference_update(step["source"] for step in dropped["steps"])
            payload["truncated"] = True
        if focused and focused["workflow"] > len(workflow):
            payload["focus"] = None
        return self._page(payload, sources)

    def _seen_page(self, mark):
        if mark in self.pages:
            return True
        self.pages.add(mark)
        return False

    async def study_notes(self, offset: int = 0) -> dict:
        """Read an approved saved notes page. Continue with the returned offset."""
        if not self.notes:
            raise AgentFailure("consent_required", "Sharing study notes requires local consent.")
        offset = index(offset)
        await self.verify()
        if self._seen_page(("notes", offset)):
            return {"omitted": "This notes page was already requested in this turn."}
        data = await self._read("read_study_notes", offset=offset)
        if data.get("notes_revision") != self.revisions[1] or data.get("offset") != offset:
            raise AgentFailure("study_changed", "The notes changed while reading them.")
        ref = f"notes:{offset}"
        return self._page({"source": ref, "text": self.text(data.get("text"), 5500),
                           "page_may_be_clipped": True,
                           "next_offset": next_page(data, "next_offset", offset)}, {ref})

    async def notebook_cells(self, offset: int = 0) -> dict:
        """List approved live cell sources, including unsaved edits, without output or kernel data."""
        if not self.live:
            raise AgentFailure("consent_required", "Sharing live notebook source requires local consent.")
        offset = index(offset)
        await self.verify()
        if self._seen_page(("cells", offset)):
            return {"omitted": "This notebook page was already requested in this turn."}
        data = await self._read("read_open_notebook", offset=offset)
        if self._live_revision(data) != self.revisions[2]:
            raise AgentFailure("study_changed", "The live notebook changed while reading it.")
        cells = []
        for entry in data.get("cells", [])[:5]:
            cell = index(entry.get("index"))
            cells.append({"source": f"cell:{cell}", "index": cell, "kind": self.text(entry.get("type"), 24),
                          "text": self.text((entry.get("source") or {}).get("text"), 1000),
                          "preview": True})
        return self._page({"cells": cells, "unsaved": data.get("dirty") is True,
                           "next_offset": next_page(data, "next_offset", offset)},
                          {cell["source"] for cell in cells})

    async def notebook_cell(self, cell: int, text_offset: int = 0) -> dict:
        """Read an approved cell source by zero-based index. Continue with next_text_offset."""
        if not self.live:
            raise AgentFailure("consent_required", "Sharing live notebook source requires local consent.")
        cell, text_offset = index(cell), index(text_offset)
        await self.verify()
        if self._seen_page(("cell", cell, text_offset)):
            return {"omitted": "This cell segment was already requested in this turn."}
        data = await self._read("read_notebook_cell", cell=cell, text_offset=text_offset)
        if data.get("status") == "cell_missing":
            return {"status": "cell_missing"}
        if self._live_revision(data) != self.revisions[2] or data.get("index") != cell:
            raise AgentFailure("study_changed", "The live notebook changed while reading the cell.")
        ref = f"cell:{cell}"
        return self._page({"source": ref, "text": self.text(data.get("text"), 5500),
                           "page_may_be_clipped": True,
                           "next_text_offset": next_page(data, "next_text_offset", text_offset)}, {ref})
