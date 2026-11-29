# Vision support

Qwen3.8-Flash-Next supports image understanding through Gufo's BF16 projector.
The projector `mmproj-BF16.gguf` is pinned to the same model revision, added
to the shared manifest, downloaded and SHA256-verified. Its size is 907542944
bytes (approximately 0.85 GiB). The full six-file manifest totals 115028765978 bytes.

Windows and Linux profiles enable vision for the next Gufo launch. The Windows
launcher supplies `--mmproj`; the shared Linux launcher does the same.
The running server has MTP disabled; the Windows profile requests MTP for
the next launch. No firmware or driver allocation settings were changed.

## Activation on this Windows machine

Vision is verified at 32K with MTP disabled. The live image check returned
"Left to right: red square, blue circle." See `logs/vision/response.json`.
The requested 128K + MTP + vision attempt failed memory admission: a session
needed 5272146260 bytes (4.9 GiB), while HIP reported zero available capacity.
Vision weights occupied 903984064 bytes. The restored 32K AR server
auto-discovered the projector and passed image inference.
The Windows profile retains 128K, MTP and vision for the next attempt, which
requires additional device-memory headroom. Increasing VGM to 96 GB and rebooting
was proposed but has not been tested. A subsequent investigation found a
matching Windows HIP double-counting issue; see [MEMORY.md](MEMORY.md).
The admission failure does not establish physical memory exhaustion. Test
corrected WDDM accounting before treating a larger VGM reservation as necessary.

From the project root, run:

```powershell
.\windows\Enable-Vision.ps1
```

The helper verifies the projector, refuses to interrupt an active request,
restarts Gufo in the background, checks `/props`, runs a real image test,
restarts the dashboard and opens the browser. It reloads the model once.
On memory failure, inspect `logs/windows/gufo-vision*.log` and try a smaller
context, such as `Start-Model.ps1 -Context 16384`. To restore AR, explicitly pass
`-Mtp:$false`. `-NoVision` only omits the explicit projector argument; Gufo may
still auto-discover the downloaded projector, so it does not force text-only mode.

## Ubuntu

```bash
bash linux/download-model.sh
bash linux/start-model.sh
# In another terminal:
python3 tests/vision_smoke.py
bash linux/start-dashboard.sh
```

Vision is enabled by the Linux profile. Use `--no-vision` to omit the explicit
projector argument. Upstream may auto-discover a projector beside a target;
this project's projector is in the model root while target shards are in
`UD-Q4_K_XL/`. Native Linux GPU and vision inference remain unverified.

## Browser image input

Once the running Gufo process reports vision support, the chat's attachment
button is enabled. Select up to two PNG/JPEG images, preview or remove them,
then send a prompt. An image-only message gets a default description prompt.
Each file may be at most 4 MiB; the entire request, including image history,
must fit within 8 MiB. The dashboard accepts uploaded data URLs, not remote URLs.

Images use `detail: low` to limit image-token and memory costs. Original images
remain in the conversation for subsequent questions. Images count toward the
model's context. Browser storage limits may prevent large image conversations
from persisting; the GUI reports a storage error while keeping the live chat.

## Verification

`tests/vision_smoke.py` generates a small PNG containing a red square on the
left and a blue circle on the right. It asks the model to identify the colors
and shapes without naming them in the prompt. It records the fixture and full
API response in `logs/vision/`. This narrow test does not validate general OCR
or image quality. It passed against the Windows 32K AR server.

Unit coverage validates multimodal payload preservation, base64/format checks,
image count limits and projector inclusion in launcher arguments. Historical
text-only results in the handoff remain valid for the earlier configuration.
