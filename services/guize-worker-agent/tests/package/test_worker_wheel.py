"""Verify offline Worker installation without inherited Python packages."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys


WORKER = Path(__file__).resolve().parents[2]
REPO = WORKER.parents[1]


def test_worker_wheel_starts_outside_the_repository(tmp_path):
    wheelhouse = os.environ.get("GUIZE_WORKER_TEST_WHEELHOUSE")
    assert wheelhouse, "Set GUIZE_WORKER_TEST_WHEELHOUSE to the local Worker dependency wheels."
    dependency_wheels = Path(wheelhouse).resolve(strict=True)
    source = tmp_path / "source"
    shutil.copytree(WORKER, source)
    wheels = tmp_path / "wheels"
    subprocess.run([
        sys.executable, "-m", "pip", "wheel", "--no-index", "--no-deps",
        "--no-build-isolation", "--wheel-dir", str(wheels), str(source),
    ], check=True, cwd=tmp_path)
    wheel, = sorted(wheels.glob("guize_worker-*.whl"))
    environment = tmp_path / "environment"
    subprocess.run([sys.executable, "-m", "venv", "--without-pip", str(environment)], check=True)

    scripts = environment / ("Scripts" if sys.platform == "win32" else "bin")
    python = scripts / ("python.exe" if sys.platform == "win32" else "python")
    worker = scripts / ("guize-worker.exe" if sys.platform == "win32" else "guize-worker")
    config = (environment / "pyvenv.cfg").read_text(encoding="utf-8")
    assert "include-system-site-packages = false" in config
    probe = "import importlib.util; print(importlib.util.find_spec('yaml') is None)"
    assert subprocess.check_output([str(python), "-I", "-c", probe], cwd=tmp_path).strip() == b"True"
    subprocess.run([sys.executable, "-m", "pip", "--python", str(python), "install", "--no-index",
                    "--only-binary", ":all:", "--find-links", str(dependency_wheels), str(wheel)],
                   check=True, cwd=tmp_path)

    sdk = tmp_path / "worker-sdk-v1.zip"
    subprocess.run([sys.executable, str(REPO / "specs/contracts/runtime/build_worker_sdk.py"), str(sdk)],
                   check=True, cwd=tmp_path)
    run = subprocess.run([str(worker), "--sdk", str(sdk)], cwd=tmp_path,
                         check=True, capture_output=True, text=True, encoding="utf-8")
    result = json.loads(run.stdout)
    assert result["status"] == "ready"
    assert result["protocolVersion"] == "worker-v1"
    assert result["verifiedCases"] == 40

    invalid = tmp_path / "invalid-sdk.zip"
    invalid.write_bytes(b"not a worker SDK")
    rejected = subprocess.run([str(worker), "--sdk", str(invalid)], cwd=tmp_path,
                              capture_output=True, text=True, encoding="utf-8")
    assert rejected.returncode == 1
