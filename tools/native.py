"""Windows x64. Pinned development binaries and a private, loopback-only seven-node OffCKB lab."""

from pathlib import Path
import os
import sys
import hashlib
import shutil
import subprocess as sp
import socket
import tarfile
import zipfile
import urllib.request
import json
import time

if os.name != "nt":
    raise SystemExit("Use the Linux instructions in SETUP.md.")
base = Path(__file__).resolve().parents[1]
work = Path(
    os.environ.get("ADGLANCE_RUNTIME", Path(os.environ["LOCALAPPDATA"]) / "AdGlance/FiveNodes")
).resolve()
root = work / "native"
state = work / "f"
chain = state / "local/offckb-nodejs/Data/devnet"
cli = root / "node_modules/@offckb/cli/build/index.js"
sys.path.insert(0, str(base / "backend"))
from fiber import Unavailable, require
import channels
import server


def fetch(name, url, sha):
    dest = root / name
    if not dest.exists():
        with urllib.request.urlopen(url, timeout=120) as res:
            data = res.read()
        require(hashlib.sha256(data).hexdigest() == sha, "Download checksum mismatch.")
        dest.write_bytes(data)
    require(hashlib.sha256(dest.read_bytes()).hexdigest() == sha, "Unexpected cached installer.")
    return dest


def tools():
    require(not work.is_relative_to(base), "Keep all runtime data outside the source folder.")
    root.mkdir(parents=True, exist_ok=True)
    require(
        shutil.which("node")
        and int(sp.check_output(["node", "-p", "process.versions.node.split('.')[0]"])) >= 22,
        "Install Windows Node 22+ with npm.",
    )
    if not cli.exists():
        tgz = fetch(
            "offckb.tgz",
            "https://registry.npmjs.org/@offckb/cli/-/cli-0.5.1.tgz",
            "de3e335de28ce4d0af944f9eb6fcdde954e9579fb794f251cec0030a1e400616",
        )
        npm = next(
            (
                p
                for p in (
                    root / "npm/bin/npm-cli.js",
                    Path(shutil.which("node")).parent / "node_modules/npm/bin/npm-cli.js",
                )
                if p.is_file()
            ),
            None,
        )
        require(npm, "Install Windows npm next to node.exe.")
        sp.run(
            [
                "node",
                npm,
                "install",
                "--prefix",
                root,
                "--cache",
                root / "cache",
                "--ignore-scripts",
                "--no-audit",
                "--no-fund",
                "--save-exact",
                tgz,
            ],
            check=True,
            cwd=root,
        )
    require(
        json.loads((cli.parents[1] / "package.json").read_text())["version"] == "0.5.1",
        "OffCKB version mismatch.",
    )
    if not (root / "ckb.exe").exists():
        path = fetch(
            "ckb.zip",
            "https://github.com/nervosnetwork/ckb/releases/download/v0.208.0/ckb_v0.208.0_x86_64-pc-windows-msvc.zip",
            "60b52a4c9b81817f6cda57c9292d004c9ac93597fad2dc6dc0be0389ff03f7da",
        )
        with zipfile.ZipFile(path) as z:
            (root / "ckb.exe").write_bytes(
                z.read(next(n for n in z.namelist() if Path(n).name == "ckb.exe"))
            )
    if not (root / "fnn.exe").exists():
        path = fetch(
            "fnn.tar.gz",
            "https://github.com/nervosnetwork/fiber/releases/download/v0.9.0/fnn_v0.9.0-x86_64-windows.tar.gz",
            "b9eb9d3a63e082aca9fcdfbe0260b54edbabee987050fde1467fa5fe15b9c480",
        )
        with tarfile.open(path) as t:
            (root / "fnn.exe").write_bytes(
                t.extractfile(next(m for m in t if Path(m.name).name == "fnn.exe")).read()
            )
    for exe, sha in (
        ("ckb.exe", "9a0c8294191c6b122d71a6851e8ccd70938f2e65fda8137d95deefcbeeb1cf14"),
        ("fnn.exe", "6949de110029fefb06e9489fe7a79674c8cc28949290422277c1497688401769"),
    ):
        require(
            hashlib.sha256((root / exe).read_bytes()).hexdigest() == sha,
            "Unexpected development binary.",
        )


def off(*args):
    return sp.run(
        ["node", cli, *args],
        cwd=root,
        stdout=sp.PIPE,
        stderr=sp.STDOUT,
        timeout=240,
        creationflags=sp.CREATE_NO_WINDOW,
    )


def free(ports):
    for p in ports:
        try:
            with socket.socket() as s:
                s.bind(("127.0.0.1", p))
        except OSError:
            raise Unavailable(f"Port {p} is busy. No process was stopped.") from None


def init():
    free([8114, 8115, 18114, 28114, *range(21714, 21721), *range(8344, 8351)])
    if not chain.exists():
        shutil.copytree(cli.parents[1] / "ckb/devnet", chain)
        for file, old, new in [
            ("ckb.toml", "0.0.0.0/tcp/8115", "127.0.0.1/tcp/8115"),
            ("ckb-miner.toml", "http://ckb:8114/", "http://127.0.0.1:8114"),
        ]:
            path = chain / file
            original = path.read_text(encoding="utf8")
            require(old in original, "Template changed.")
            path.write_text(original.replace(old, new), encoding="utf8", newline="\n")
    require(
        "/ip4/127.0.0.1/tcp/8115" in (chain / "ckb.toml").read_text(encoding="utf8"),
        "Loopback required.",
    )
    manifest = chain / "fiber/nodes.yml"
    if manifest.exists():
        import re

        ids = [
            int(x)
            for x in re.findall(r"(?m)^\s*- id: (\d+)\s*$", manifest.read_text(encoding="utf8"))
        ]
        require(ids in (list(range(1, 6)), list(range(1, 8))), "Check the AdGlance node manifest.")
        if len(ids) == 5:
            print("Adding two service receivers to the existing AdGlance lab.", flush=True)
            # fiber init locates ckb list-hashes through the pinned default install path.
            binary = chain.parent / "bins/0.208.0/ckb.exe"
            require(binary.resolve().is_relative_to(state.resolve()), "Keep all tools in this lab.")
            binary.parent.mkdir(parents=True, exist_ok=True)
            if not binary.exists():
                shutil.copyfile(root / "ckb.exe", binary)
            require(
                binary.read_bytes() == (root / "ckb.exe").read_bytes(), "Unexpected CKB helper."
            )
            require(
                off("node", "--binary-path", root / "ckb.exe", "--daemon").returncode == 0,
                "Local startup failed.",
            )
            try:
                require(
                    off(
                        "fiber", "init", "--nodes", "7", "--binary-path", root / "fnn.exe"
                    ).returncode
                    == 0,
                    "Could not add the two dedicated receivers. Keep existing data and retry.",
                )
            finally:
                stop()
            for _ in range(45):
                try:
                    free([8114, 8115, 18114, 28114])
                    break
                except Unavailable:
                    time.sleep(1)
            else:
                raise Unavailable("Wait for the dedicated devnet to finish restarting.")
    print("Starting the private CKB devnet and seven Fiber nodes.", flush=True)
    require(
        off(
            "node",
            "--fiber",
            "--fiber-nodes",
            "7",
            "--binary-path",
            root / "ckb.exe",
            "--fnn-binary-path",
            root / "fnn.exe",
            "--daemon",
        ).returncode
        == 0,
        "Local startup did not complete. Inspect the isolated daemon log.",
    )


def stop():
    require(
        (chain / "data/logs/daemon.pid").is_file() and cli.is_file(), "No AdGlance daemon found."
    )
    require(off("node", "stop").returncode == 0, "Use this launcher with --stop to retry.")
    print("AdGlance development nodes stopped.")


def main():
    option = sys.argv[1:]
    require(
        option in ([], ["--stop"], ["--attach"], ["--check"]), "Use --attach, --check or --stop."
    )
    require(
        not (chain / "fork.json").exists()
        and not (state / "roam/offckb-nodejs/Config/settings.json").exists(),
        "This launcher requires a dedicated unmodified development environment.",
    )
    if option != ["--stop"]:
        tools()
    os.environ.update(
        APPDATA=str(state / "roam"),
        LOCALAPPDATA=str(state / "local"),
        HOME=str(state),
        USERPROFILE=str(state),
        ADGLANCE_OFFCKB_JS=str(cli),
        ADGLANCE_LAB_ROOT=str(chain),
        NO_COLOR="1",
        RAYON_NUM_THREADS="2",
        TOKIO_WORKER_THREADS="2",
    )
    if option == ["--stop"]:
        return stop()
    if option == ["--check"]:
        return print("Pinned native tools verified. No new processes started.")
    free([8767])
    if not option:
        init()
    for _ in range(35):
        try:
            channels.verify()
            break
        except (Unavailable, KeyError, sp.SubprocessError):
            time.sleep(2)
    else:
        raise Unavailable("The isolated nodes are not ready. Retry with --attach.")
    channels.prepare()
    sys.argv = [
        "server.py",
        "--participant-rewards",
        "--port",
        "8767",
        "--data",
        str(work / "live-data"),
        "--receiver-lab",
        str(work / "lab-runs"),
    ]
    print(
        "Three participant and two service receivers ready. Stop the dashboard and its devnet with Ctrl+C.",
        flush=True,
    )
    try:
        server.main()
    finally:
        stop()


if __name__ == "__main__":
    try:
        main()
    except Unavailable as e:
        raise SystemExit(str(e))
    except (OSError, sp.SubprocessError, ValueError) as e:
        raise SystemExit(
            f"AdGlance could not finish startup ({type(e).__name__}). See SETUP.md."
        ) from None
