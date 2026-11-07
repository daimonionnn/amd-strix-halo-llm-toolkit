"""Live vision check: generate a PNG fixture and ask Gufo to identify its shapes."""
import argparse
import base64
import json
from pathlib import Path
import struct
import sys
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
from toolkit import request_json


def fixture_png():
    width, height = 256, 128
    pixels = bytearray()
    for y in range(height):
        pixels.append(0)
        for x in range(width):
            color = (255, 255, 255)
            if 32 <= x < 96 and 32 <= y < 96:
                color = (240, 20, 20)
            elif (x - 192) ** 2 + (y - 64) ** 2 <= 32 ** 2:
                color = (20, 40, 240)
            pixels.extend(color)

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(pixels)) + chunk(b"IEND", b"")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=18080)
    args = parser.parse_args()
    base = f"http://127.0.0.1:{args.port}"
    props = request_json(base + "/props")
    if not props.get("modalities", {}).get("vision"):
        raise SystemExit("Vision is not enabled in the running server. Restart Gufo with the projector.")
    root = Path(__file__).resolve().parents[1]
    output = root / "logs/vision"
    output.mkdir(parents=True, exist_ok=True)
    png = fixture_png()
    (output / "shapes.png").write_bytes(png)
    payload = {"model": props["model_alias"], "temperature": 0, "max_tokens": 128,
               "chat_template_kwargs": {"enable_thinking": False},
               "messages": [{"role": "user", "content": [
                   {"type": "image_url", "image_url": {"url": "data:image/png;base64," + base64.b64encode(png).decode(), "detail": "low"}},
                   {"type": "text", "text": "Identify the two colored shapes from left to right. State each color and shape in English."}]}]}
    result = request_json(base + "/v1/chat/completions", payload, timeout=180)
    (output / "response.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    answer = result["choices"][0]["message"]["content"]
    words = answer.lower()
    if not all(word in words for word in ("red", "blue", "circle")) or not any(word in words for word in ("square", "rectangle")):
        raise SystemExit(f"Vision response did not identify the fixture: {answer}")
    print(f"PASS: {answer}")


if __name__ == "__main__":
    main()
