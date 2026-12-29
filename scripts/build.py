#!/usr/bin/env python3
# Copyright 2026 Daniel Morris
# SPDX-License-Identifier: Apache-2.0
"""Cross-target whole-graph build driver for `rattle-web` (dev & --o3),
discovering workspace crate graphs dynamically from `Seed.toml` manifests."""

import argparse
import os
import subprocess
import time
import tomllib
from graphlib import TopologicalSorter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_RATTLE = Path(os.environ.get("RATTLE_ROOT", ROOT.parent / "rattle")).resolve()
ASYNC_ROOT = Path(os.environ.get("RATTLE_ASYNC_ROOT", ROOT.parent / "rattle-async")).resolve()
CLI_ROOT = Path(os.environ.get("RATTLE_CLI_ROOT", ROOT.parent / "rattle-cli")).resolve()
TLS_ROOT = Path(os.environ.get("RATTLE_TLS_ROOT", ROOT.parent / "rattle-tls")).resolve()
H2_ROOT = Path(os.environ.get("RATTLE_H2_ROOT", ROOT.parent / "rattle-h2")).resolve()
STD = {
    "core": [],
    "os": ["core"],
    "global": ["core"],
    "access": ["core", "os"],
    "alloc": ["core", "global"],
    "heap": ["core", "os", "access", "alloc"],
    "std": ["core", "os", "access", "heap", "global", "alloc"],
}


def discover_graph(rattle_root: Path) -> tuple[dict[str, Path], dict[str, list[str]], list[str]]:
    sources: dict[str, Path] = {
        name: rattle_root / "rattle" / "library" / name / "src" / "lib.rt"
        for name in STD
    }
    graph: dict[str, list[str]] = {k: list(v) for k, v in STD.items()}
    for root in (ASYNC_ROOT, CLI_ROOT, TLS_ROOT, H2_ROOT, ROOT):
        for path in sorted((root / "crates").glob("*/Seed.toml")):
            seed = tomllib.loads(path.read_text(encoding="utf-8"))
            name = seed["seed"]["name"]
            sources[name] = path.parent / "src" / "lib.rt"
            deps = list(seed.get("dependencies", {}).keys())
            graph[name] = ["core", "os", "std", *deps]

    top_libs = ["rattle_async", "rattle_cli", "rattle_tls", "rattle_h2", "rattle_web"]
    needed = TopologicalSorter()
    pending = list(top_libs)
    seen: set[str] = set()
    while pending:
        name = pending.pop()
        if name in seen:
            continue
        if name not in graph:
            raise SystemExit(f"missing crate `{name}`; check sibling repo checkouts")
        seen.add(name)
        needed.add(name, *graph[name])
        pending.extend(graph[name])
    order = list(needed.static_order())
    return sources, graph, order


def build_whole(entry: Path, output: Path, target: str, o3: bool, rattle_root: Path, rattle_bin: Path, threads: int) -> None:
    cwd = rattle_root / "rattle"
    t0 = time.monotonic()
    sources, graph, order = discover_graph(rattle_root)

    app_name = entry.stem
    app_deps = ["core", "os", "std"] + [n for n in order if n not in STD]
    specs = [
        f"{name}={sources[name].resolve()}" + ("," + ",".join(graph[name]) if graph[name] else "")
        for name in order
    ]
    specs.append(f"{app_name}={entry.resolve()},{','.join(app_deps)}")

    output.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        str(rattle_bin), "build", "--unproved", "--target", target,
        "--crate-name", app_name, "--output", str(output.resolve()),
        "--threads", str(threads), "--library-crates", ",".join(STD),
    ]
    if o3:
        cmd.append("-O3")
    cmd.extend(specs)
    subprocess.run(cmd, cwd=cwd, check=True)
    print(f"[build:whole] {app_name} -> {output} ({output.stat().st_size:,} bytes in {time.monotonic() - t0:.2f}s, target={target}, o3={o3})")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("entry", type=Path)
    ap.add_argument("--target", default="arm64-macos", choices=["arm64-macos", "aarch64-linux", "x86_64-linux"])
    ap.add_argument("--o3", action="store_true")
    ap.add_argument("-o", "--output", type=Path, required=True)
    ap.add_argument("-j", "--threads", type=int, default=8)
    args = ap.parse_args()
    rattle_bin = DEFAULT_RATTLE / "build" / "rattle"
    build_whole(args.entry, args.output, args.target, args.o3, DEFAULT_RATTLE, rattle_bin, args.threads)


if __name__ == "__main__":
    main()
