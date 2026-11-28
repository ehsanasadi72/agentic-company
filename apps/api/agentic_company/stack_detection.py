"""Static, bounded stack detection. NEVER install or execute repository code."""

import json
import os
from pathlib import Path

# Only marker paths / small package manifests are examined; no dependency execution.
SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "dist", "build", "vendor", "target", ".next", "__pycache__"}
MARKERS = {
    "Python": {"pyproject.toml", "requirements.txt", "pipfile", "poetry.lock"},
    "Node.js": {"package.json", "pnpm-lock.yaml", "yarn.lock", "package-lock.json"},
    "Go": {"go.mod"},
    "Rust": {"cargo.toml"},
    "Java": {"pom.xml", "build.gradle", "build.gradle.kts"},
    "PHP": {"composer.json", "artisan"},
    "Docker": {"dockerfile", "compose.yml", "compose.yaml", "docker-compose.yml"},
    "Kubernetes": {"kustomization.yaml", "kustomization.yml", "chart.yaml"},
    "Terraform": {"main.tf", "versions.tf", "terraform.tf"},
    "WordPress": {"wp-config.php", "wp-config-sample.php", "wp-load.php"},
}


def detect_stack(root: Path, max_entries: int = 2500, max_depth: int = 4) -> dict:
    """Return evidence-backed hints, not a guarantee that the app builds or runs."""
    root = root.resolve(strict=True)
    if not root.is_dir():
        raise ValueError("Not a directory")
    found: dict[str, set[str]] = {}
    manifests: set[str] = set()
    visited = 0
    truncated = False
    for current, dirs, files in os.walk(root, followlinks=False):
        location = Path(current)
        depth = len(location.relative_to(root).parts)
        if depth > max_depth:
            dirs[:] = []
            continue
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not (location / d).is_symlink())
        for filename in sorted(files):
            p = location / filename
            if p.is_symlink():
                continue
            visited += 1
            if visited > max_entries:
                truncated = True
                dirs[:] = []
                break
            marker = filename.lower()
            relative = p.relative_to(root).as_posix()
            if filename == "package.json" or filename == "pyproject.toml" or filename == "go.mod":
                manifests.add(relative)
            for technology, markers in MARKERS.items():
                if marker in markers:
                    found.setdefault(technology, set()).add(relative)
            if filename == "package.json" and p.stat().st_size <= 96 * 1024:
                try:
                    obj = json.loads(p.read_text(encoding="utf-8"))
                    deps = {**obj.get("dependencies", {}), **obj.get("devDependencies", {})}
                    for name, package in (("Next.js", "next"), ("React", "react"), ("Vue", "vue"), ("NestJS", "@nestjs/core")):
                        if package in deps:
                            found.setdefault(name, set()).add(relative)
                except (OSError, UnicodeError, ValueError, TypeError, AttributeError):
                    pass
        if truncated:
            break
        if depth == max_depth:
            dirs[:] = []
    if (root / "wp-content").is_dir() and not (root / "wp-content").is_symlink():
        found.setdefault("WordPress", set()).add("wp-content/")
    woo_path = root / "wp-content/plugins/woocommerce"
    if woo_path.resolve().is_relative_to(root) and woo_path.is_dir():
        found.setdefault("WooCommerce", set()).add("wp-content/plugins/woocommerce/")
    return {
        "technologies": sorted(found),
        "evidence": {key: sorted(files)[:16] for key, files in sorted(found.items())},
        "monorepo_hint": len({str(Path(path).parent) for path in manifests}) > 1,
        "scanned_entries": min(visited, max_entries),
        "truncated": truncated,
        "method": "static_file_inspection",
    }
