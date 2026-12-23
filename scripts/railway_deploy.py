#!/usr/bin/env python3
"""Build an allowlisted Railway upload. Never upload the working directory."""
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "vendor/purffle-shorts"


def bundle(target):
    for name in ("pyproject.toml", "LICENSE", "README.md"):
        shutil.copyfile(SOURCE / name, target / name)
    for item in (SOURCE / "purffle_shorts").rglob("*"):
        if item.is_symlink() or not item.is_file() or item.suffix not in {".py", ".ttf", ".txt", ".png"}:
            continue
        dest = target / item.relative_to(SOURCE)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(item, dest)
    for path in (ROOT / "cloud").glob("*.py"):
        shutil.copyfile(path, target / path.name)
    (target/"art").mkdir()
    for path in (ROOT/"cloud/art").glob("*.png"):
        shutil.copyfile(path,target/"art"/path.name)
    ig = ROOT/"vendor/instagram-agent-skill"
    (target/"skills").mkdir()
    shutil.copyfile(ig/"LICENSE",target/"skills/LICENSE")
    for skill in ("ig-reel","ig-human","ig-plan"):
        dest = target/"skills"/skill
        dest.mkdir()
        for path in (ig/"skills"/skill).iterdir():
            if path.is_file() and not path.is_symlink() and path.suffix in {".py",".json",".md"}:
                shutil.copyfile(path,dest/path.name)
    docker = (SOURCE / "Dockerfile").read_text().split("EXPOSE 8765")[0]
    # Railway's Docker builder only allows cache mounts, not stage bind mounts.
    docker = docker.replace("RUN --mount=type=bind,from=wheels,source=/wheels,target=/wheels ",
                            "COPY --from=wheels /wheels /wheels\nRUN ")
    (target / "Dockerfile").write_text(docker + (ROOT / "cloud/Dockerfile.tail").read_text())


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        bundle(Path(folder))
        subprocess.run(["npx", "--yes", "@railway/cli", "up", folder, "--path-as-root",
                        "--service", "studio3d", "--ci"], cwd=ROOT, check=True)
