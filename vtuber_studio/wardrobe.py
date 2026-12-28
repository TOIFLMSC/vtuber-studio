"""A draft editor with explicit approval and reconciliation after a lost reply."""

from dataclasses import dataclass, replace
from math import isfinite
from typing import Protocol


@dataclass(frozen=True)
class Look:
    outfit: str
    headset: bool = True
    microphone: bool = True
    angle_deg: float = 0.0

    def __post_init__(self) -> None:
        if not isinstance(self.outfit, str) or not self.outfit.strip():
            raise ValueError("Choose an outfit")
        if type(self.headset) is not bool or type(self.microphone) is not bool:
            raise ValueError("Accessory switches must be boolean")
        if not isfinite(self.angle_deg) or not -180 <= self.angle_deg <= 180:
            raise ValueError("Angle must be within -180 to 180 degrees")

    @property
    def microphone_visible(self) -> bool:
        return self.headset and self.microphone


@dataclass(frozen=True)
class Snapshot:
    version: int
    look: Look


@dataclass(frozen=True)
class Change:
    baseline: Snapshot
    draft: Look


class Renderer(Protocol):
    """Read the current authoritative snapshot, then conditionally apply a look."""

    def read(self) -> Snapshot: ...

    def apply(self, change: Change) -> Snapshot: ...


class Conflict(RuntimeError):
    """Another controller changed the active look."""


class DemoRenderer:
    """In-memory renderer with a one-shot lost-reply simulation."""

    def __init__(self, initial: Look) -> None:
        self._active = Snapshot(0, initial)
        self.drop_next_reply = False

    def read(self) -> Snapshot:
        return self._active

    def apply(self, change: Change) -> Snapshot:
        if change.baseline != self._active:
            raise Conflict("Look changed since the preview")
        self._active = Snapshot(self._active.version + 1, change.draft)
        if self.drop_next_reply:
            self.drop_next_reply = False
            raise TimeoutError("Renderer reply unavailable")
        return self._active


class Wardrobe:
    """One editor per operator. Calls are serial. Approval lives in memory only."""

    def __init__(self, renderer: Renderer) -> None:
        self._renderer = renderer
        self._active = renderer.read()
        self._draft = self._active.look
        self._review: Change | None = None
        self._needs_sync = False

    @property
    def active(self) -> Snapshot:
        return self._active

    @property
    def draft(self) -> Look:
        return self._draft

    @property
    def needs_sync(self) -> bool:
        return self._needs_sync

    def edit(self, **fields) -> Look:
        self._draft = replace(self.draft, **fields)
        self._review = None
        return self.draft

    def preview(self) -> Change:
        if self.needs_sync:
            raise Conflict("Read the renderer before requesting approval")
        if self.draft == self.active.look:
            raise ValueError("No changes to review")
        self._review = Change(self.active, self.draft)
        return self._review

    def cancel(self) -> None:
        self._review = None

    def confirm(self, reviewed: Change) -> Snapshot:
        if self.needs_sync or self._review is None or reviewed is not self._review:
            raise Conflict("Request a fresh preview")
        self.cancel()
        self._needs_sync = True
        updated = self._renderer.apply(reviewed)
        if updated.look != reviewed.draft or updated.version <= reviewed.baseline.version:
            raise Conflict("Unexpected renderer response")
        self._active = updated
        self._needs_sync = False
        return updated

    def reconcile(self) -> Snapshot:
        """Read only. Keep the local draft and invalidate any outstanding approval."""
        self.cancel()
        self._needs_sync = True
        self._active = self._renderer.read()
        self._needs_sync = False
        return self.active
