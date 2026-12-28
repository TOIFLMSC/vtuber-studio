"""Check an OBS scene collection as data, without opening a device or editing files."""

from dataclasses import dataclass
from typing import Any


class SceneError(ValueError):
    """A collection cannot establish an unambiguous source binding."""


@dataclass(frozen=True)
class Overlay:
    width: int
    height: int
    visible: bool
    locked: bool
    layer: int


def _records(value: Any) -> list[dict]:
    if not isinstance(value, list) or not all(isinstance(row, dict) for row in value):
        raise SceneError("Expected a list of objects")
    return value


def _unique(matches: list[dict], kind: str) -> dict:
    if len(matches) != 1:
        raise SceneError(f"Expected exactly one {kind}")
    return matches[0]


def inspect_overlay(collection: dict, scene_name: str, source_name: str) -> Overlay:
    """Resolve a direct OBS scene item by both display name and stable source UUID.

    The caller specifies which source represents the avatar. This check cannot
    establish whether a sender exists or whether the source is producing frames.
    """
    if not isinstance(collection, dict):
        raise SceneError("Expected a scene collection object")
    if not all(isinstance(s, str) and s.strip() for s in (scene_name, source_name)):
        raise SceneError("Both names are required")
    if scene_name == source_name:
        raise SceneError("A scene cannot be its own avatar source")
    resolution = collection.get("resolution")
    if not isinstance(resolution, dict) or not all(
        type(resolution.get(axis)) is int and resolution[axis] > 0 for axis in ("x", "y")
    ):
        raise SceneError("Expected a positive canvas resolution")
    sources = _records(collection.get("sources"))
    scene = _unique([s for s in sources if s.get("name") == scene_name], "scene")
    if scene.get("id") != "scene" or not isinstance(scene.get("settings"), dict):
        raise SceneError("The selected scene is invalid")
    source = _unique([s for s in sources if s.get("name") == source_name], "avatar source")
    uuid = source.get("uuid")
    if not isinstance(uuid, str) or not uuid.strip():
        raise SceneError("Missing source UUID")
    _unique([s for s in sources if s.get("uuid") == uuid], "source with this UUID")
    items = _records(scene["settings"].get("items"))
    item = _unique(
        [i for i in items if i.get("source_uuid") == uuid or i.get("name") == source_name],
        "direct avatar item",
    )
    if item.get("source_uuid") != uuid or item.get("name") != source_name:
        raise SceneError("The item name and UUID refer to different sources")
    if not all(type(item.get(key)) is bool for key in ("visible", "locked")):
        raise SceneError("Expected explicit visibility and lock flags")
    return Overlay(resolution["x"], resolution["y"], item["visible"], item["locked"], items.index(item))
