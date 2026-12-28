# VTuber Studio

An offline toolkit for testing avatar changes before they reach a stream. Preview an outfit, simulate a lost renderer reply and check whether the change took effect. Inspect an exported OBS scene collection for a broken avatar source binding.

**Early developer preview.** This release contains a Python library, a CLI and an in-memory renderer. The desktop editor and live Warudo and OBS connections are planned. You can run every example without a camera, broadcasting software, network connection or account.

## Try the demo

From the repository root with Python 3.12 and the standard library:

```sh
python -m vtuber_studio demo
```

The simulator builds a scene in memory and changes the outfit from Everyday to Concert. The renderer accepts the change and loses its reply. The editor reads back the current state. Check that `after_lost_reply.version` is **1**. A second write would have advanced it again.

The demo also scales a smile channel and recovers a known delay injected into synthetic motion data. Those numbers describe the fixture only.

## Check an OBS scene

Export a **copy** of your scene collection in OBS and keep it outside this checkout. Pass the exact names of a scene and the direct source that carries your avatar, such as a Warudo feed.

```sh
python -m vtuber_studio inspect collection.json --scene "Stage" --source "Avatar"
```

The command reads one UTF-8 JSON file. It prints the canvas size, visibility, lock state and zero-based item index. It leaves the file unchanged. A missing or ambiguous reference exits with code 2. The [supported format](docs/interfaces.md#obs-collection) is intentionally small. Source settings, credentials, audio routing and media paths are never included in the result.

## Use the wardrobe from Python

```python
from vtuber_studio.wardrobe import DemoRenderer, Look, Wardrobe

editor = Wardrobe(DemoRenderer(Look("Everyday")))
editor.edit(outfit="Concert", angle_deg=15)
change = editor.preview()
print(change.baseline.look, "→", change.draft)

# In a UI, wait for a separate confirmation event here.
print(editor.confirm(change))
```

A microphone keeps its own settings while its parent headset is hidden. Expression controls have a separate interface. A wardrobe confirmation changes only the outfit and its accessories.

## Develop

```sh
python -B -m unittest discover -s tests -v
```

See [interfaces and UI boundaries](docs/interfaces.md) for the renderer contract, scene checks and measurement assumptions. [Contribution guidelines](AGENTS.md) describe the offline checks and the data allowed in test fixtures.
