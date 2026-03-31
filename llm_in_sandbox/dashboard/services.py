"""
Business logic for the dashboard: trajectory discovery, container listing, agent launching.
"""
import json
import os
import re
from pathlib import Path
from typing import List, Dict, Any, Optional


def discover_trajectories(output_root: Path) -> List[Dict[str, Any]]:
    """Scan output directory for trajectory.json files and return summaries."""
    results = []
    if not output_root.exists():
        return results

    for entry in sorted(output_root.iterdir(), reverse=True):
        if not entry.is_dir():
            continue
        traj_file = entry / "trajectory.json"
        if not traj_file.exists():
            continue
        try:
            with open(traj_file, "r") as f:
                data = json.load(f)
            problem = data.get("problem_statement", "")
            steps = data.get("steps", [])
            metadata = data.get("metadata", {})
            results.append({
                "run_id": entry.name,
                "problem_statement": problem[:200],
                "step_count": len(steps),
                "total_steps": metadata.get("total_steps", len(steps)),
                "timestamp": entry.name,  # directory name is typically a timestamp
            })
        except (json.JSONDecodeError, KeyError):
            continue
    return results


def load_trajectory(output_root: Path, run_id: str) -> Optional[Dict[str, Any]]:
    """Load a single trajectory by run_id."""
    traj_file = output_root / run_id / "trajectory.json"
    if not traj_file.exists():
        return None
    with open(traj_file, "r") as f:
        return json.load(f)


def list_containers() -> List[Dict[str, Any]]:
    """List Docker containers related to llm-in-sandbox."""
    try:
        import docker
        client = docker.from_env()
        containers = client.containers.list(all=True)
        results = []
        for c in containers:
            image_name = ""
            if c.image and c.image.tags:
                image_name = c.image.tags[0]
            elif c.image:
                image_name = c.image.short_id
            results.append({
                "id": c.short_id,
                "name": c.name,
                "image": image_name,
                "status": c.status,
                "created": str(c.attrs.get("Created", "")),
            })
        return results
    except Exception:
        return []


def discover_output_files(output_root: Path, run_id: str) -> List[Dict[str, Any]]:
    """List output files for a given run."""
    files_dir = output_root / run_id / "files"
    if not files_dir.exists():
        return []

    results = []
    for root, dirs, files in os.walk(files_dir):
        for fname in files:
            fpath = Path(root) / fname
            rel_path = fpath.relative_to(files_dir)
            ext = fpath.suffix.lower()
            previewable = ext in (
                ".html", ".htm", ".svg", ".png", ".jpg", ".jpeg",
                ".gif", ".webp", ".txt", ".md", ".py", ".json", ".csv",
                ".xml", ".yaml", ".yml", ".log",
            )
            results.append({
                "name": str(rel_path),
                "size": fpath.stat().st_size,
                "extension": ext,
                "previewable": previewable,
            })
    return results


def get_file_path(output_root: Path, run_id: str, file_path: str) -> Optional[Path]:
    """Safely resolve a file path within a run's output, preventing directory traversal."""
    files_dir = (output_root / run_id / "files").resolve()
    target = (files_dir / file_path).resolve()
    if not str(target).startswith(str(files_dir)):
        return None
    if not target.exists():
        return None
    return target
