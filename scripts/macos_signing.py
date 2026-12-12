"""Verify the ad-hoc Desktop seal and every embedded Mach-O on macOS."""

import subprocess
from pathlib import Path

# Thin and universal Mach-O headers, in either byte order and word size.
MACH_O_MAGIC = {
    bytes.fromhex(value)
    for value in (
        "feedface", "cefaedfe", "feedfacf", "cffaedfe",
        "cafebabe", "bebafeca", "cafebabf", "bfbafeca",
    )
}


def verify_bundle(bundle):
    bundle = Path(bundle)
    if not bundle.is_dir() or bundle.suffix != ".app":
        raise ValueError("Expected the packaged Desktop .app bundle.")
    # Verification only: never repair or re-sign a potentially damaged artifact.
    subprocess.run([
        "codesign", "--verify", "--deep", "--strict", "--verbose=2", str(bundle),
    ], check=True, timeout=120)
    details = subprocess.run([
        "codesign", "--display", "--verbose=4", str(bundle),
    ], check=True, capture_output=True, text=True, timeout=30)
    seal = details.stdout + details.stderr
    if (
        "Signature=adhoc" not in seal
        or "linker-signed" in seal
        or "Sealed Resources version=" not in seal
    ):
        raise ValueError("Desktop must have an ad-hoc signature with sealed resources.")

    # --deep alone need not discover native code stored under Resources. Include
    # the PyInstaller controller, Python extensions/libraries, uv and all helpers.
    native_files = 0
    for path in sorted((bundle / "Contents").rglob("*")):
        if path.is_symlink() or not path.is_file():
            continue
        with path.open("rb") as handle:
            if handle.read(4) not in MACH_O_MAGIC:
                continue
        subprocess.run([
            "codesign", "--verify", "--strict", "--verbose=2", str(path),
        ], check=True, timeout=30)
        native_files += 1
    if not native_files:
        raise ValueError("Desktop contains no verified Mach-O binaries.")
    return {"mode": "ad-hoc", "verified": True, "native_files": native_files}
