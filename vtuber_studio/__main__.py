"""Run the simulator or inspect a copy of an exported OBS collection."""

import argparse
import json
from dataclasses import asdict
from pathlib import Path
from random import Random

from .expressions import apply_gain
from .motion import estimate_delay
from .obs import SceneError, inspect_overlay
from .wardrobe import DemoRenderer, Look, Wardrobe


def synthetic_scene() -> dict:
    """A minimal collection fragment, never imported into OBS."""
    source = {"name": "Avatar", "uuid": "avatar-source"}
    item = {"name": source["name"], "source_uuid": source["uuid"], "visible": True, "locked": True}
    scene = {"id": "scene", "name": "Stage", "settings": {"items": [item]}}
    return {"resolution": {"x": 1920, "y": 1080}, "sources": [source, scene]}


def demo() -> dict:
    renderer = DemoRenderer(Look("Everyday"))
    wardrobe = Wardrobe(renderer)
    wardrobe.edit(outfit="Concert", angle_deg=15.0)
    approval = wardrobe.preview()
    renderer.drop_next_reply = True
    try:
        wardrobe.confirm(approval)
    except TimeoutError:
        wardrobe.reconcile()

    rng = Random(42)
    signal = [rng.random() for _ in range(100)]
    delayed = [0.0] * 3 + signal[:-3]
    fit = estimate_delay(signal, delayed, interval_ms=10, max_shift=8)
    return {
        "mode": "synthetic",
        "overlay": asdict(inspect_overlay(synthetic_scene(), "Stage", "Avatar")),
        "reviewed": asdict(approval),
        "after_lost_reply": asdict(wardrobe.active),
        "smile_percent": round(apply_gain(0.4, 1.1) * 100),
        "synthetic_delay": asdict(fit) if fit else None,
    }


def main() -> None:
    parser = argparse.ArgumentParser(prog="vtuber_studio", allow_abbrev=False)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("demo", help="Run the synthetic scenario")
    inspect = commands.add_parser("inspect", help="Check an exported OBS scene collection")
    inspect.add_argument("collection", type=Path)
    inspect.add_argument("--scene", required=True)
    inspect.add_argument("--source", required=True)
    args = parser.parse_args()
    if args.command == "demo":
        result = demo()
    else:
        try:
            collection = json.loads(args.collection.read_text(encoding="utf-8-sig"))
            result = asdict(inspect_overlay(collection, args.scene, args.source))
        except SceneError as error:
            parser.error(str(error))
        except (OSError, UnicodeError, json.JSONDecodeError, RecursionError):
            parser.error("Cannot read a UTF-8 scene collection")
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
