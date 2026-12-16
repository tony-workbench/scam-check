"""Generate the live page's pictures with FAL nano-banana-pro (paid), then shrink them to 256 px JPEGs.

    ~/.local/run_ipv4.sh python scripts/make_images.py [name ...]
"""
import base64
import os
import subprocess
import sys
import time

import httpx

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "web", "img")
STYLE = ("Soft glossy clay 3D icon, single centered object, rounded shapes, gentle studio light, "
         "plain near-black background (#0b0d10), no text, no letters, no logos.")
PICS = {
    "logo": "A chat speech bubble with a magnifying glass over it, the glass lens glowing soft amber.",
    "hook": "A shiny silver fishing hook with a tiny paper envelope hanging on it.",
    "sprout": "A tiny green seedling just sprouting from a small pot of soil.",
    "notebook": "A small open notebook with a pen, a bookmark ribbon, warm paper.",
    "parcel": "A brown cardboard parcel box tied with string.",
    "bank": "A small classical bank building with columns, pale stone color.",
    "briefcase": "A brown leather briefcase with a few banknotes sticking out.",
    "key": "A brass house key on a ring with a small paper price tag, no writing.",
    "padlock": "A closed steel padlock with a red warning glow.",
    "coin": "A single gold coin standing on its edge, generic symbol, a small rocket beside it.",
    "envelope": "A white paper envelope with a green round check badge.",
    "phone": "A modern smartphone lying at a slight angle, dark blank screen.",
}


def main(names):
    key = base64.b64decode(os.environ["FAL_KEY_B64"]).decode().strip()
    os.makedirs(OUT, exist_ok=True)
    for name in names or PICS:
        for wait in (0, 5, 20, 60):
            time.sleep(wait)
            try:
                r = httpx.post("https://fal.run/fal-ai/nano-banana-pro", timeout=300,
                               headers={"Authorization": f"Key {key}"},
                               json={"prompt": f"{PICS[name]} {STYLE}", "aspect_ratio": "1:1", "num_images": 1})
                r.raise_for_status()
                url = r.json()["images"][0]["url"]
                raw = os.path.join(OUT, f"{name}.png")
                open(raw, "wb").write(httpx.get(url, timeout=120).content)
                subprocess.run(["sips", "-s", "format", "jpeg", "-s", "formatOptions", "82", "-Z", "256", raw,
                                "--out", os.path.join(OUT, f"{name}.jpg")], check=True, capture_output=True)
                os.remove(raw)
                print("ok", name)
                break
            except Exception as e:
                print("retry", name, type(e).__name__)
        else:
            print("FAIL", name)


if __name__ == "__main__":
    main(sys.argv[1:])
