"""OPS-053: replay real thaw transitions with the candidate validator."""
import importlib.util
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location(
    "guard", ROOT / "scripts/check-program-lifecycle-guards.py"
)
guard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)

failed = False
for head in ("f0a864379ea1bf6818403ea1b7e26f5147072421", "256bee42eeb3d85f9901decb198d163be7ddecc0"):
    base = subprocess.check_output(
        ["git", "rev-parse", head + "^1"], cwd=ROOT, text=True
    ).strip()
    # The production wrapper checks out the candidate head before reading these files.
    # Read the same Git blobs here while keeping the updated validator available.
    original = guard.load_current
    guard.load_current = lambda root, path: guard.load_ref(root, head, path)
    try:
        errors = []
        guard.validate_recovery_transition(str(ROOT), base, head, errors)
        print(head, base, errors or "PASS")
        failed |= bool(errors)
    finally:
        guard.load_current = original

raise SystemExit(int(failed))
