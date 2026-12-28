import json
import subprocess
import sys
import tempfile
import unittest
from copy import deepcopy
from dataclasses import FrozenInstanceError
from pathlib import Path
from random import Random
from unittest.mock import patch

from vtuber_studio.__main__ import demo, synthetic_scene
from vtuber_studio.expressions import apply_gain
from vtuber_studio.motion import estimate_delay
from vtuber_studio.obs import SceneError, inspect_overlay
from vtuber_studio.wardrobe import Conflict, DemoRenderer, Look, Wardrobe


class WardrobeTests(unittest.TestCase):
    def setUp(self):
        self.initial = Look("Blue")
        self.renderer = DemoRenderer(self.initial)
        self.editor = Wardrobe(self.renderer)

    def test_preview_is_immutable_and_cancel_does_not_apply(self):
        self.editor.edit(outfit="Gold")
        review = self.editor.preview()
        with self.assertRaises(FrozenInstanceError):
            review.draft.outfit = "Green"
        self.editor.cancel()
        with self.assertRaises(Conflict):
            self.editor.confirm(review)
        self.assertEqual(self.renderer.read().look, self.initial)

    def test_stale_approval_invalid_even_after_returning_to_same_look(self):
        self.editor.edit(microphone=False)
        review = self.editor.preview()
        self.editor.edit(microphone=True)
        self.editor.edit(microphone=False)
        self.editor.preview()
        with self.assertRaises(Conflict):
            self.editor.confirm(review)
        self.assertEqual(self.renderer.read().version, 0)

    def test_child_state_survives_parent_toggle(self):
        self.editor.edit(microphone=False, angle_deg=12.5)
        self.editor.edit(headset=False)
        self.assertFalse(self.editor.draft.microphone_visible)
        self.editor.edit(headset=True)
        self.assertFalse(self.editor.draft.microphone)
        self.assertEqual(self.editor.draft.angle_deg, 12.5)
        self.editor.edit(microphone=True, headset=False)
        self.assertFalse(self.editor.draft.microphone_visible)
        self.assertTrue(self.editor.edit(headset=True).microphone_visible)

    def test_lost_reply_requires_read_and_never_replays(self):
        self.renderer.drop_next_reply = True
        self.editor.edit(outfit="Gold")
        review = self.editor.preview()
        with self.assertRaises(TimeoutError):
            self.editor.confirm(review)
        self.assertTrue(self.editor.needs_sync)
        with self.assertRaises(Conflict):
            self.editor.confirm(review)
        with self.assertRaises(Conflict):
            self.editor.preview()
        self.assertEqual(self.editor.reconcile().look.outfit, "Gold")
        self.assertFalse(self.editor.needs_sync)
        with self.assertRaises(ValueError):
            self.editor.preview()
        self.assertEqual(self.renderer.read().version, 1)

    def test_external_change_cannot_be_overwritten_silently(self):
        rival = Wardrobe(self.renderer)
        rival.edit(outfit="Gold")
        self.editor.edit(outfit="Red")
        review = self.editor.preview()
        rival.confirm(rival.preview())
        with self.assertRaises(Conflict):
            self.editor.confirm(review)
        self.assertEqual(self.editor.reconcile().look.outfit, "Gold")
        self.assertEqual(self.editor.draft.outfit, "Red")
        self.assertEqual(self.editor.confirm(self.editor.preview()).version, 2)

    def test_failed_reconciliation_keeps_draft_and_disables_preview(self):
        self.editor.edit(outfit="Green")
        old = self.editor.preview()
        with patch.object(self.renderer, "read", side_effect=TimeoutError):
            with self.assertRaises(TimeoutError):
                self.editor.reconcile()
        self.assertTrue(self.editor.needs_sync)
        self.assertEqual(self.editor.draft.outfit, "Green")
        with self.assertRaises(Conflict):
            self.editor.preview()
        self.editor.reconcile()
        with self.assertRaises(Conflict):
            self.editor.confirm(old)
        self.assertEqual(self.renderer.read().version, 0)

    def test_unexpected_reply_requires_sync(self):
        self.editor.edit(outfit="Green")
        reviewed = self.editor.preview()
        with patch.object(self.renderer, "apply", return_value=self.editor.active):
            with self.assertRaises(Conflict):
                self.editor.confirm(reviewed)
        self.assertTrue(self.editor.needs_sync)
        with self.assertRaises(Conflict):
            self.editor.confirm(reviewed)
        self.assertEqual(self.editor.reconcile().look, self.initial)

    def test_wardrobe_does_not_accept_expression_parameters(self):
        with self.assertRaises(TypeError):
            self.editor.edit(smile=0.45)
        self.assertAlmostEqual(apply_gain(0.40, 1.10), 0.44)
        self.assertEqual(apply_gain(0.8, 2), 1.0)
        self.assertIsNone(apply_gain(None, 1.10))
        with self.assertRaises(ValueError):
            apply_gain(0.3, float("nan"))
        self.assertEqual(self.editor.draft, self.initial)

    def test_rejects_invalid_settings(self):
        for invalid in ({"outfit": " "}, {"headset": "off"}, {"angle_deg": float("nan")}):
            with self.assertRaises(ValueError):
                self.editor.edit(**invalid)
        self.assertEqual(self.editor.draft, self.initial)


class OverlayTests(unittest.TestCase):
    def test_read_only(self):
        scene = synthetic_scene()
        original = deepcopy(scene)
        result = inspect_overlay(scene, "Stage", "Avatar")
        self.assertEqual(result.layer, 0)
        self.assertTrue(result.visible)
        self.assertEqual(scene, original)

    def test_ambiguous_or_malformed_scenes_fail_closed(self):
        for fault in ("alias", "uuid", "missing", "shape", "resolution", "flag"):
            with self.subTest(fault=fault):
                scene = synthetic_scene()
                source, container = scene["sources"]
                item = container["settings"]["items"][0]
                if fault == "alias":
                    scene["sources"].append(dict(source, uuid="other"))
                if fault == "uuid":
                    item["source_uuid"] = "wrong"
                if fault == "missing":
                    container["settings"]["items"].clear()
                if fault == "shape":
                    scene["sources"].append(None)
                if fault == "resolution":
                    scene["resolution"]["x"] = True
                if fault == "flag":
                    item["visible"] = "false"
                with self.assertRaises(SceneError):
                    inspect_overlay(scene, "Stage", "Avatar")

    def test_cli_uses_copy_and_never_echoes_scene_contents(self):
        scene = synthetic_scene()
        scene["extra"] = "unrelated setting"
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "sample.json"
            file.write_text(json.dumps(scene), encoding="utf-8-sig")
            before = file.read_bytes()
            cmd = [
                sys.executable, "-B", "-m", "vtuber_studio", "inspect", str(file),
                "--scene", "Stage", "--source", "Avatar",
            ]
            result = subprocess.run(
                cmd, capture_output=True, text=True, check=True, timeout=10,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            self.assertTrue(json.loads(result.stdout)["locked"])
            self.assertNotIn(scene["extra"], result.stdout + result.stderr)
            self.assertEqual(file.read_bytes(), before)


class DelayTests(unittest.TestCase):
    def test_direction_and_amplitude(self):
        rng = Random(12)
        a = [rng.random() for _ in range(120)]
        b = [0.0] * 4 + [0.5 + 2 * x for x in a[:-4]]
        for source, target, sign in ((a, b, 1), (b, a, -1)):
            delay = estimate_delay(source, target, interval_ms=5, max_shift=9)
            self.assertEqual(delay.lag_ms, sign * 20)
            self.assertAlmostEqual(delay.correlation, 1.0)
            self.assertLess(delay.runner_up, delay.correlation)

    def test_missing_evidence(self):
        for size in (8, 50):
            flat = [0.0] * size
            self.assertIsNone(estimate_delay(flat, flat, interval_ms=5, max_shift=4))
        with self.assertRaises(ValueError):
            estimate_delay([], [0.0], interval_ms=5, max_shift=4)

    def test_demo_is_repeatable(self):
        first = demo()
        self.assertEqual(first, demo())
        self.assertEqual(first["after_lost_reply"]["version"], 1)
        self.assertEqual(first["synthetic_delay"]["lag_ms"], 30)
