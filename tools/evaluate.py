"""Run a paired evaluation on one verified BS12, using the already staged VI model."""
import argparse
import hashlib
from pathlib import Path
import re
import subprocess
import time
import zipfile

PKG = "com.signapse.drive.lab"


def select(adb):
    listing = subprocess.check_output([adb, "devices", "-l"], text=True)
    for tid in re.findall(r"^\S+\s+device\s+.*model:DSB_0230\b.*transport_id:(\d+)", listing, re.M):
        target = [adb, "-t", tid]
        serial = subprocess.check_output(target+["shell", "getprop ro.serialno"], text=True)
        if serial.strip() == "77d3be71":
            return target
    raise RuntimeError("No verified BS12")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("adb")
    parser.add_argument("folder", type=Path)
    parser.add_argument("batch", choices=["dev", "test", "commands"])
    parser.add_argument("profiles", nargs="+", choices=["BASE", "PAD", "BEAM"])
    parser.add_argument("--threads", type=int, choices=[1, 2], default=2)
    args = parser.parse_args()
    root = args.folder.resolve()
    if root.is_relative_to(Path(__file__).resolve().parents[1]):
        raise ValueError("Use an external directory")
    target = select(args.adb)

    def shell(cmd):
        return subprocess.check_output(target+["shell", cmd], timeout=60).decode().strip()

    def private(cmd):
        return shell(f"run-as {PKG} sh -c 'cd files && {cmd}'")

    path = root / (args.batch+".zip")
    with zipfile.ZipFile(path) as archive:
        count = len(archive.namelist())//2
    data = path.read_bytes()
    shell(f"am force-stop {PKG}")
    try:
        subprocess.run(target+["exec-in", f"run-as {PKG} sh -c 'umask 077; cat > files/eval.zip'"],
                       input=data, check=True, timeout=60)
        if private("sha256sum eval.zip").split()[0] != hashlib.sha256(data).hexdigest():
            raise RuntimeError("Transfer mismatch")
        for profile in args.profiles:
            shell(f"am force-stop {PKG}")
            private(f"rm -f report && echo vi {args.threads} {profile} > batch")
            shell(f"am start -W -n {PKG}/.LabActivity")
            end = time.monotonic()+360
            while time.monotonic() < end:
                time.sleep(2)
                report = private("if test -f report; then cat report; fi")
                if report:
                    break
                if not shell(f"pidof {PKG} || true"):
                    raise RuntimeError("Lab process exited")
            lines = report.splitlines()
            if len(lines) != count+2 or lines[1] != f"profile={profile}" or not lines[0].startswith(
                    f"model=vi threads={args.threads} ") or not all(
                    row.startswith(f"id={i} ") for i, row in enumerate(lines[2:])):
                raise RuntimeError("Incomplete report")
            output = root / f"{args.batch}-{profile}-{args.threads}.txt"
            output.write_text("\n".join(lines)+"\n", encoding="utf8", newline="\n")
            print(output.name, count, flush=True)
    finally:
        try:
            shell(f"am force-stop {PKG}")
        finally:
            private("rm -f eval.zip batch")


if __name__ == "__main__":
    main()
