#!/usr/bin/env python3
# Copyright 2026 Daniel Morris
# SPDX-License-Identifier: Apache-2.0
"""Cross-target fast incremental + whole-graph build driver for `rattle-web` (dev & --o3)."""

import argparse
import os
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_RATTLE = Path(os.environ.get("RATTLE_ROOT", "/Users/dan/code/rattle"))
ASYNC_ROOT = Path(os.environ.get("RATTLE_ASYNC_ROOT", "/Users/dan/code/rattle-async"))
CLI_ROOT = Path(os.environ.get("RATTLE_CLI_ROOT", "/Users/dan/code/rattle-cli"))
TLS_ROOT = Path(os.environ.get("RATTLE_TLS_ROOT", "/Users/dan/code/rattle-tls"))
H2_ROOT = Path(os.environ.get("RATTLE_H2_ROOT", "/Users/dan/code/rattle-h2"))
LIBRARY_CRATES = "core,os,access,heap,global,alloc,std"
STD_ORDER = ["core", "os", "global", "access", "alloc", "heap", "std"]

ASYNC_CRATES = [
    ("rattle_async_core", "core/src/lib.rt", ["core", "std"]),
    ("rattle_async_sync", "sync/src/lib.rt", ["core", "os", "std", "rattle_async_core"]),
    ("rattle_async_channels", "channels/src/lib.rt", ["core", "os", "std", "rattle_async_core"]),
    ("rattle_async_metrics", "metrics/src/lib.rt", ["core", "os", "std", "rattle_async_core"]),
    ("rattle_async_executor", "executor/src/lib.rt", ["core", "os", "std", "rattle_async_core", "rattle_async_sync", "rattle_async_metrics"]),
    ("rattle_async_sim", "sim/src/lib.rt", ["core", "os", "std", "rattle_async_core", "rattle_async_sync", "rattle_async_executor"]),
    ("rattle_async_sim_net", "sim_net/src/lib.rt", ["core", "os", "std", "rattle_async_core", "rattle_async_sim"]),
    ("rattle_async_io", "io/src/lib.rt", ["core", "os", "std", "rattle_async_core"]),
    ("rattle_async_reactor", "reactor/src/lib.rt", ["core", "os", "std", "rattle_async_core"]),
    ("rattle_async_net", "net/src/lib.rt", ["core", "os", "std", "rattle_async_core", "rattle_async_reactor"]),
    ("rattle_async_fs", "fs/src/lib.rt", ["core", "os", "std", "rattle_async_core", "rattle_async_sync", "rattle_async_executor", "rattle_async_reactor", "rattle_async_net"]),
    ("rattle_async", "rattle_async/src/lib.rt", [
        "core", "os", "std", "rattle_async_core", "rattle_async_sync", "rattle_async_channels",
        "rattle_async_metrics", "rattle_async_executor", "rattle_async_sim", "rattle_async_sim_net",
        "rattle_async_io", "rattle_async_reactor", "rattle_async_net", "rattle_async_fs",
    ]),
]

CLI_CRATES = [
    ("rattle_cli", "core/src/lib.rt", ["core", "std"]),
]

TLS_CRATES = [
    ("rattle_tls_core", "core/src/lib.rt", ["core", "std"]),
    ("rattle_tls_aes", "aes/src/lib.rt", ["core", "std"]),
    ("rattle_tls_crypto", "crypto/src/lib.rt", ["core", "std"]),
    ("rattle_tls", "tls/src/lib.rt", ["core", "std", "rattle_async_core", "rattle_tls_core", "rattle_tls_aes", "rattle_tls_crypto"]),
]

H2_CRATES = [
    ("rattle_h2_core", "core/src/lib.rt", ["core", "std"]),
    ("rattle_h2_hpack", "hpack/src/lib.rt", ["core", "std", "rattle_h2_core"]),
    ("rattle_h2", "h2/src/lib.rt", ["core", "std", "rattle_async_core", "rattle_h2_core", "rattle_h2_hpack"]),
]

WEB_CRATES = [
    ("rattle_web_core", "core/src/lib.rt", ["core", "std"]),
    ("rattle_web", "web/src/lib.rt", [
        "core", "std", "rattle_async_core", "rattle_cli", "rattle_tls", "rattle_h2_core", "rattle_h2_hpack", "rattle_h2", "rattle_web_core",
    ]),
]


def compile_crate(rattle_bin: Path, cwd: Path, name: str, root_rt: Path, deps: list[str], dirs: dict[str, Path], out_dir: Path, threads: int) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    newest = max(p.stat().st_mtime for p in root_rt.parent.rglob("*.rt"))
    cif, crtc, cmir = out_dir / f"{name}.interface", out_dir / f"{name}.rtc", out_dir / f"{name}.mir"
    if cif.exists() and crtc.exists() and cmir.exists() and cmir.stat().st_mtime >= newest:
        return
    dep_flags = []
    for d in deps:
        dd = dirs[d]
        dep_flags += ["--interface", str(dd / f"{d}.interface"), "--codegen-interface", str(dd / f"{d}.rtc")]
    subprocess.run([str(rattle_bin), "interface", "--library-crates", LIBRARY_CRATES, "--threads", str(threads),
                    "--crate-name", name, "--output", str(cif), "--codegen-output", str(crtc),
                    *dep_flags, str(root_rt.resolve())], cwd=cwd, check=True)
    subprocess.run([str(rattle_bin), "mir", "--library-crates", LIBRARY_CRATES, "--threads", str(threads),
                    "--crate-name", name, "--output", str(cmir), *dep_flags, str(root_rt.resolve())], cwd=cwd, check=True)


def build_fast_arm64(entry: Path, output: Path, target: str, o3: bool, rattle_root: Path, rattle_bin: Path, threads: int) -> None:
    std_cache = ASYNC_ROOT / "build" / "stdlib-cache"
    async_mir = ASYNC_ROOT / "build" / "fast-mir"
    cli_mir = CLI_ROOT / "build" / "fast-mir"
    tls_mir = TLS_ROOT / "build" / "fast-mir"
    h2_mir = H2_ROOT / "build" / "fast-mir"
    work = ROOT / "build" / "fast-mir"
    work.mkdir(parents=True, exist_ok=True)
    cwd = rattle_root / "rattle"
    t0 = time.monotonic()

    dirs: dict[str, Path] = {c: std_cache for c in STD_ORDER}
    mirs = [str(std_cache / f"{c}.mir") for c in STD_ORDER]

    for base_root, mir_dir, clist in [
        (ASYNC_ROOT, async_mir, ASYNC_CRATES),
        (CLI_ROOT, cli_mir, CLI_CRATES),
        (TLS_ROOT, tls_mir, TLS_CRATES),
        (H2_ROOT, h2_mir, H2_CRATES),
        (ROOT, work, WEB_CRATES),
    ]:
        for name, rel, deps in clist:
            compile_crate(rattle_bin, cwd, name, base_root / "crates" / rel, deps, dirs, mir_dir, threads)
            dirs[name] = mir_dir
            mirs.append(str(mir_dir / f"{name}.mir"))

    all_names = [c[0] for c in ASYNC_CRATES + CLI_CRATES + TLS_CRATES + H2_CRATES + WEB_CRATES]
    app_deps = ["core", "os", "std"] + all_names
    dep_flags = []
    for d in app_deps:
        dd = dirs[d]
        dep_flags += ["--interface", str(dd / f"{d}.interface"), "--codegen-interface", str(dd / f"{d}.rtc")]

    app_name = entry.stem
    app_mir = work / f"{app_name}-{target}.mir"
    subprocess.run([str(rattle_bin), "mir", "--library-crates", LIBRARY_CRATES, "--threads", str(threads),
                    "--crate-name", app_name, "--output", str(app_mir), *dep_flags, str(entry.resolve())], cwd=cwd, check=True)
    mirs.append(str(app_mir))
    output.parent.mkdir(parents=True, exist_ok=True)
    link_cmd = [str(rattle_bin), "arm64-link", "--unproved", "--target", target, "--crate-name", app_name, "--output", str(output.resolve())]
    if o3:
        link_cmd.append("-O3")
    link_cmd.extend(mirs)
    subprocess.run(link_cmd, cwd=cwd, check=True)
    print(f"[build:fast] {app_name} -> {output} ({output.stat().st_size:,} bytes in {time.monotonic() - t0:.2f}s, target={target}, o3={o3})")


def build_whole(entry: Path, output: Path, target: str, o3: bool, rattle_root: Path, rattle_bin: Path, threads: int) -> None:
    cwd = rattle_root / "rattle"
    lib = cwd / "library"
    t0 = time.monotonic()
    output.parent.mkdir(parents=True, exist_ok=True)
    specs = [
        f"core={lib / 'core/src/lib.rt'}",
        f"os={lib / 'os/src/lib.rt'},core",
        f"global={lib / 'global/src/lib.rt'},core",
        f"access={lib / 'access/src/lib.rt'},core,os",
        f"alloc={lib / 'alloc/src/lib.rt'},core,global",
        f"heap={lib / 'heap/src/lib.rt'},core,os,access,alloc",
        f"std={lib / 'std/src/lib.rt'},core,os,access,heap,global,alloc",
    ]
    crates = []
    for base_root, clist in [
        (ASYNC_ROOT, ASYNC_CRATES),
        (CLI_ROOT, CLI_CRATES),
        (TLS_ROOT, TLS_CRATES),
        (H2_ROOT, H2_CRATES),
        (ROOT, WEB_CRATES),
    ]:
        crates += [(n, base_root / "crates" / r, d) for n, r, d in clist]
    for name, root_rt, deps in crates:
        specs.append(f"{name}={root_rt.resolve()},{','.join(deps)}")
    app_deps = ["core", "os", "std"] + [c[0] for c in crates]
    specs.append(f"{entry.stem}={entry.resolve()},{','.join(app_deps)}")
    cmd = [
        str(rattle_bin), "build", "--unproved", "--target", target,
        "--crate-name", entry.stem, "--output", str(output.resolve()),
        "--threads", str(threads), "--library-crates", LIBRARY_CRATES,
    ]
    if o3:
        cmd.append("-O3")
    cmd.extend(specs)
    subprocess.run(cmd, cwd=cwd, check=True)
    print(f"[build:whole] {entry.stem} -> {output} ({output.stat().st_size:,} bytes in {time.monotonic() - t0:.2f}s, target={target}, o3={o3})")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("entry", type=Path)
    ap.add_argument("--target", default="arm64-macos", choices=["arm64-macos", "aarch64-linux", "x86_64-linux"])
    ap.add_argument("--o3", action="store_true")
    ap.add_argument("-o", "--output", type=Path, required=True)
    ap.add_argument("-j", "--threads", type=int, default=8)
    args = ap.parse_args()
    rattle_bin = DEFAULT_RATTLE / "build" / "rattle"
    if args.target in ("arm64-macos", "aarch64-linux") and not args.o3:
        build_fast_arm64(args.entry, args.output, args.target, False, DEFAULT_RATTLE, rattle_bin, args.threads)
    else:
        build_whole(args.entry, args.output, args.target, args.o3, DEFAULT_RATTLE, rattle_bin, args.threads)


if __name__ == "__main__":
    main()
