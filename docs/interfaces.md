# Interface contracts

## Renderer

The editor accepts any implementation of `Renderer` from [wardrobe.py](../vtuber_studio/wardrobe.py). The in-memory adapter exists so you can build and test controls without a running stream.

| Call | Contract |
| --- | --- |
| `read()` | Return the authoritative version and immutable look together. |
| `apply(change)` | Compare the baseline with current state. Reject a stale version. On success, return the requested look and a higher version. |
| `Wardrobe.edit(**fields)` | Change the local draft and invalidate any preview. |
| `Wardrobe.preview()` | Freeze what the operator will review. Each new preview replaces the previous one. |
| `Wardrobe.cancel()` | Drop approval while preserving the editable draft. |
| `Wardrobe.confirm(change)` | Consume that exact preview once. The call is synchronous. |
| `Wardrobe.reconcile()` | Invalidate any approval, read the active state and keep the local draft for comparison. |

Changes are serialized by the caller. If an apply fails or returns an unexpected state, `needs_sync` stays true. Present the last known state as stale, block further approval and offer a read. If that read fails, remain blocked. After a successful read, show any difference between the retained draft and the active look for fresh review. Never replay an uncertain write automatically.

A live adapter would need an authoritative compare-and-apply operation, a durable record of in-flight writes and restart recovery. The in-memory demonstration makes no cross-process delivery guarantees.

## Editor boundaries

The following describes the intended editor. The library currently models wardrobe changes and a single normalized expression channel.

| Workspace | Inspector contents |
| --- | --- |
| Wardrobe | Outfits, clothing, accessories, child items and their attachment transforms |
| Character | Static face and body shape, proportions and available parts |
| Expressions and movement | Face channels, expression previews, motion bindings and pose controls |
| Tracking | Input quality, calibration and signal recovery |
| Reactions | Temporary effects, duration and stop controls |

Keep the scene visible across workspaces. Restore the selected item and framing when the operator returns. Selecting a workspace or inspecting an item must never publish a change.

For a microphone, show **Part of headset**. Turning off the headset hides the microphone while retaining its switch and angle. Restrict the 3D inspector to position, rotation, reset and a return action. Keep unrelated controls out of the keyboard focus order. Freeze hidden draft history during full-screen preview.

In the face inspector, show input, gain and output together. For example, `apply_gain(0.4, 1.1)` yields 44% after rounding to whole percentages. Missing input stays `None`, so signal loss can be handled separately from a neutral value. Expression preview must not interrupt live speech and blinking.

## OBS collection

[inspect_overlay](../vtuber_studio/obs.py) checks a snapshot of a scene collection. It expects the following fields.

- `resolution.x` and `resolution.y` are positive integer canvas dimensions.
- `sources` contains one named scene with `id` equal to `scene` and one uniquely named avatar source with a unique non-empty `uuid`.
- The scene's `settings.items` contains exactly one direct item matching both source name and `source_uuid`. Its `visible` and `locked` fields are booleans.

The layer value is the index in the exported list. The inspector does not resolve nested groups, infer sender health, import scenes or change OBS settings. Use [synthetic_scene](../vtuber_studio/__main__.py) to create example data in memory.

## Motion delay

[estimate_delay](../vtuber_studio/motion.py) compares two equal-length traces on a common clock. Provide motion magnitudes sampled at fixed intervals. The function uses normalized correlation and a fixed overlap for every shift from `-max_shift` to `+max_shift`. A positive lag means the output follows the reference.

A flat window or fewer than ten samples in the common overlap yields no estimate. A close runner-up suggests ambiguous motion. Inspect the underlying signal before drawing conclusions, especially if the peak lies at the search boundary. This helper does not acquire footage or measure a live device.
