#!/usr/bin/env python3

import hashlib
import io
import logging
import os
import platform
import signal
import subprocess
import tarfile
import tempfile
import time
import urllib.request

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [soloist-supervisor] %(levelname)s: %(message)s"
)

log = logging.getLogger("soloist")

API_KEY = os.environ["SOLOIST_API_KEY"]
DEVICE_NAME = os.getenv("SOLOIST_DEVICE_NAME", "Raspberry Pi")
DATA_DIR = os.getenv("SOLOIST_DATA_DIR", "/data")
CACHE_DIR = os.getenv("SOLOIST_CACHE_DIR", "/cache")
UPDATE_INTERVAL = int(
    os.getenv("SOLOIST_UPDATE_INTERVAL", "86400")
)

BIN_DIR = "/opt/soloist"
BINARY = os.path.join(BIN_DIR, "soloist")

ARCH_MAP = {
    "aarch64": "arm64",
    "armv7l": "arm32",
    "x86_64": "x86_64",
}

running = True


def handle_signal(signum, frame):
    global running
    log.info("Shutdown requested")
    running = False


signal.signal(signal.SIGTERM, handle_signal)
signal.signal(signal.SIGINT, handle_signal)


def checksum(data):
    return hashlib.sha256(data).hexdigest()


def download_binary():
    machine = platform.machine()

    arch = ARCH_MAP.get(machine)

    if not arch:
        raise RuntimeError(
            f"Unsupported CPU architecture: {machine}"
        )

    url = (
        "https://soloist-builds.spotifycdn.com/"
        f"soloist_release_{arch}.tar.gz"
    )

    log.info("Checking Spotify Soloist updates (%s)", arch)

    request = urllib.request.Request(
        url,
        headers={"User-Agent": "Spotify-Soloist-Docker"}
    )

    with urllib.request.urlopen(request, timeout=120) as response:
        archive = response.read()

    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as tar:
        member = next(
            (m for m in tar.getmembers()
             if m.name.rstrip("/") == "soloist" and m.isfile()),
            None
        )

        if member is None:
            raise RuntimeError("Soloist executable missing from archive")

        extracted = tar.extractfile(member)

        if extracted is None:
            raise RuntimeError("Could not extract Soloist executable")

        binary_data = extracted.read()

    if not binary_data.startswith(b"\x7fELF"):
        raise RuntimeError("Downloaded file is not a Linux ELF executable")

    new_hash = checksum(binary_data)

    os.makedirs(BIN_DIR, exist_ok=True)

    if os.path.exists(BINARY):
        with open(BINARY, "rb") as current:
            old_hash = checksum(current.read())

        if old_hash == new_hash:
            log.info("Soloist is already up to date")
            return False

    # Atomic replacement: retain the old binary if installation fails.
    fd, temporary = tempfile.mkstemp(dir=BIN_DIR)

    try:
        with os.fdopen(fd, "wb") as output:
            output.write(binary_data)

        os.chmod(temporary, 0o755)
        os.replace(temporary, BINARY)

    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)

    log.info("Installed a new Spotify Soloist build")
    return True


def start_soloist():
    os.makedirs(DATA_DIR, exist_ok=True)
    os.makedirs(CACHE_DIR, exist_ok=True)

    command = [
        BINARY,
        "--device-name", DEVICE_NAME,
        "--api-key", API_KEY,
        "--data-dir", DATA_DIR,
        "--cache-dir", CACHE_DIR,
    ]

    log.info("Starting Soloist: %s", DEVICE_NAME)

    return subprocess.Popen(command)


def main():
    global running

    next_update = 0

    while running:

        # Initial installation and scheduled update checks
        if time.time() >= next_update:
            try:
                download_binary()
                next_update = time.time() + UPDATE_INTERVAL

            except Exception:
                log.exception("Update check failed")

                if not os.path.exists(BINARY):
                    log.error("No executable available; retrying shortly")
                    time.sleep(60)
                    continue

                # Keep the existing binary if an update fails.
                next_update = time.time() + 300

        if not running:
            break

        process = start_soloist()
        restart_for_update = False

        while running:
            return_code = process.poll()

            if return_code is not None:
                log.warning(
                    "Soloist exited with code %s", return_code
                )

                if return_code == 10:
                    # Spotify documents exit code 10 as build expiry.
                    log.warning("Build expired; forcing update check")
                    next_update = 0

                break

            if time.time() >= next_update:
                try:
                    changed = download_binary()
                    next_update = time.time() + UPDATE_INTERVAL

                    if changed:
                        log.info("New build found; restarting Soloist")
                        restart_for_update = True
                        break

                except Exception:
                    log.exception("Scheduled update failed")
                    next_update = time.time() + 300

            time.sleep(5)

        if process.poll() is None:
            process.terminate()

            try:
                process.wait(timeout=15)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()

        if running:
            time.sleep(5)

    log.info("Supervisor stopped")


if __name__ == "__main__":
    main()
