#!/usr/bin/env python3
"""
Checks run on every wheel in CI: `python scripts/audit_wheel.py WHEEL`

1. The wheel is small and holds exactly two compiled files: the Python
   module and the worker program it starts. OpenCASCADE is linked into the
   worker statically, so anything else means the build regressed.
2. Stable-ABI wheels really only use the stable ABI (abi3audit).
3. The metadata passes the checks PyPI runs on upload: it parses and
   validates with `packaging`, and every classifier is a real one. The
   upload job only runs after a merge, so this is where pull requests
   find out.
"""

import subprocess
import sys
import zipfile
from pathlib import Path

from packaging.metadata import Metadata
from trove_classifiers import classifiers

MAX_MB = 15
NATIVE = (".so", ".pyd", ".dylib", ".dll", ".exe", "/cascadio-worker")
# the Windows repair step may put the C++ runtime next to the extension
RUNTIME = ("msvcp", "vcruntime", "concrt", "vcomp")


def main(wheel: Path) -> None:
    size_mb = wheel.stat().st_size / 1e6
    archive = zipfile.ZipFile(wheel)
    native = [
        name for name in archive.namelist() if name.endswith(NATIVE) or ".so." in name
    ]
    ours = [n for n in native if not Path(n).name.lower().startswith(RUNTIME)]
    print(f"{wheel.name}: {size_mb:.1f} MB, compiled files: {native}")
    assert size_mb < MAX_MB, f"wheel is {size_mb:.1f} MB, limit is {MAX_MB} MB"
    kinds = sorted(Path(n).name.split(".")[0] for n in ours)
    assert kinds == ["_core", "cascadio-worker"], f"unexpected compiled files: {ours}"

    # raises with every problem it finds, the way PyPI rejects an upload
    (metadata_file,) = [
        n for n in archive.namelist() if n.endswith(".dist-info/METADATA")
    ]
    metadata = Metadata.from_email(archive.read(metadata_file), validate=True)
    unknown = set(metadata.classifiers or []) - classifiers
    assert not unknown, f"PyPI does not know these classifiers: {unknown}"
    print(f"metadata {metadata.metadata_version}: {metadata.name} {metadata.version}")

    if "abi3" in wheel.name:
        subprocess.run(
            ["abi3audit", "--strict", "--report", "--verbose", str(wheel)],
            check=True,
        )


if __name__ == "__main__":
    main(Path(sys.argv[1]))
