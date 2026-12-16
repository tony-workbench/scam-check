"""Copy the recorded run and the proof into web/data so web/ can be served as-is (GitHub Pages)."""
import os
import shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.makedirs(os.path.join(ROOT, "web", "data"), exist_ok=True)
for name in ("run.json", "proof.json"):
    shutil.copy(os.path.join(ROOT, "data", name), os.path.join(ROOT, "web", "data", name))
print("web/data updated")
