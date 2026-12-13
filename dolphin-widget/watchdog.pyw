"""Watchdog: if the widget dies right after an update restart,
restore backup/last-good and relaunch it."""
import os, shutil, subprocess, sys, time

root = os.path.dirname(os.path.abspath(__file__))
started = float(sys.argv[1]) if len(sys.argv) > 1 else time.time()
time.sleep(8)
heartbeat = os.path.join(root, ".heartbeat")
alive = False
try:
    alive = os.path.getmtime(heartbeat) >= started
except OSError:
    alive = False
if alive:
    sys.exit(0)
backup = os.path.join(root, "backup", "last-good")
if os.path.isdir(backup):
    for dirpath, _dirs, files in os.walk(backup):
        for name in files:
            src = os.path.join(dirpath, name)
            rel = os.path.relpath(src, backup)
            dest = os.path.join(root, rel)
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            shutil.copy2(src, dest)
subprocess.Popen([sys.executable, os.path.join(root, "muse_widget.pyw")])
