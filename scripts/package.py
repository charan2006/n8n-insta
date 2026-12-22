#!/usr/bin/env python3
"""Create the client ZIP from an allowlist and a passing integration report."""
import json
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

root = Path(__file__).resolve().parents[1]
output = root / "Reel-Factory-Client.zip"
report = json.loads((root / "data/work/mock-e2e-report.json").read_text())
assert report["passed"] == report["total"] == 18 and not report["failed"]
qc = json.loads((root / "data/out/test-n8n.qc.json").read_text())
assert qc["ok"]
results = {
    "scope": "Local n8n and FFmpeg with mock external APIs. No client credentials or posts in this test.",
    "generatedAt": report["generatedAt"],
    "scenarios": {r["name"]: r["status"] for r in report["results"]},
    "offlineHindiSample": {k: qc[k] for k in ("width", "height", "vcodec", "acodec", "fps",
                                               "sample_rate", "duration", "bytes", "faststart")},
}
for demo in sorted((root / "data/purffle").glob("**/output/*/metadata.json"), key=lambda p:p.stat().st_mtime, reverse=True):
    meta = json.loads(demo.read_text())
    if not meta.get("storyboard") or meta.get("caption_language") != "en":
        continue
    results["animatedSample"] = {
        "scope": "Local " + meta.get("animation_engine", "2D") + " render with Hindi narration and English captions.",
        "duration": meta["duration"], "resolution": meta["resolution"], "voice": meta["voice"],
        "scenes": len(meta["storyboard"]), "sources": [item["source"] for item in meta["visuals"]],
    }
    break
files = [root / name for name in [
    "README.md", "SETUP.md", "HOSTING.md", "RAILWAY.md", ".env.example", ".gitignore", "docker-compose.yml",
    "docker-compose.mock.yml", "n8n/Dockerfile", "workflows/01-reel-factory.json",
    "workflows/02-error-alerts.json", "scripts/build-workflow.py", "scripts/install.sh",
    "scripts/import-workflows.sh", "scripts/manage.py", "scripts/finalize-video.sh",
    "scripts/mock_server.py", "scripts/mock_e2e.py",
    "scripts/cloud.py", "scripts/cloud_schedule.py", "scripts/railway_deploy.py", "scripts/test_cloud.py",
    "scripts/series_export.py",
    "scripts/illustrate.py", "cloud/evenings.py", "cloud/paper.py", "cloud/mira.svg",
    "cloud/Dockerfile.tail", "cloud/generate.py", "cloud/server.py", "cloud/delivery.py",
    "cloud/episodes.py", "cloud/series_render.py", "cloud/cast3d.py", "cloud/stage.py", "cloud/advance.py",
]]
files.extend(sorted((root/"cloud/art").glob("*.png")))
vendor = root / "vendor/purffle-shorts"
files.extend(vendor / name for name in ["Dockerfile", ".dockerignore", "pyproject.toml", "README.md", "LICENSE"])
files.extend(f for f in sorted((vendor / "purffle_shorts").rglob("*"))
             if f.is_file() and f.suffix in {".py", ".html", ".css", ".js", ".svg", ".png", ".woff2", ".ttf", ".txt"})
with ZipFile(output, "w", ZIP_DEFLATED) as archive:
    for f in files:
        assert not f.is_symlink()
        archive.write(f, "Reel-Factory/" + str(f.relative_to(root)))
    archive.writestr("Reel-Factory/TEST-RESULTS.json", json.dumps(results, indent=2) + "\n")
with ZipFile(output) as archive:
    assert archive.testzip() is None
    print(f"{output.name}: {len(archive.namelist())} files, {output.stat().st_size:,} bytes")
