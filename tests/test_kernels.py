"""Offline checks for the Kaggle kernel scripts: they build, and the image model is named in one place only.

Run: python tests/test_kernels.py
"""
import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pipeline import config, kernels  # noqa: E402

# 1. the painter is named once, in config: every kernel that paints or redraws uses that name
src = (ROOT / "pipeline" / "kernels.py").read_text(encoding="utf-8")
assert "FLUX.2-klein-9B" not in src and "FLUX.2-klein-4B" not in src, "the image model is hard-coded in kernels.py"
assert config.IMAGE_MODEL.startswith("black-forest-labs/FLUX.2-klein-")
print("PASS the image model is named only in config")

# 2. the images and engine scripts build, and a trial can choose its own model and tag
for step, args in (("images", {}), ("images", {"model": "black-forest-labs/FLUX.2-klein-4B", "tag": "test9_",
                                              "scenes": ["scene_001"]}), ("engine", {})):
    s = kernels.script(step, "ep009", args)
    ast.parse(s)
    assert "IMAGE_MODEL" in s, step
print("PASS kernel scripts build and read the model from config")

# 3. a step's settings reach the kernel as Python values, yes/no and empty ones included (test6 died on `true`)
args = {"layers_trial": True, "redo": False, "seed": None, "scenes": ["scene_001"], "tag": "test6_"}
s = kernels.script("engine", "ep009", args)
ns = {}
exec(s[:s.index("CODE_ZIP")], ns)
assert ns["ARGS"] == args, ns["ARGS"]
print("PASS settings with True/False/None reach the kernel")

# 4. every round paints four candidates per scene, all different, and the style forbids lettering and steam
img = kernels.script("images", "ep014", {})
ns = {}
exec(img[img.index("STYLE = "):img.index("def qload")], ns)
assert all(len(v) == 4 for v in ns["SEEDS"].values()), ns["SEEDS"]
assert len({x for v in ns["SEEDS"].values() for x in v}) == 12
assert "no lettering" in ns["STYLE"] and "no steam" in ns["STYLE"], ns["STYLE"]
print("PASS four candidates a round; the style forbids lettering and steam")

# 5. the reveal script builds, saves layers per scene, and the engine pulls them
rv = kernels.script("reveal", "ep014", {})
ast.parse(rv)
assert "layers/" in rv and "_meta.json" in rv and "keep" in rv
eng = kernels.script("engine", "ep014", {})
assert '"layers__"' in eng and "layers_dir" in eng
assert "multiplane.py" in kernels.SPIKE
print("PASS the reveal script builds; the engine reads its layers")

print("\nALL KERNEL TESTS PASSED")
