import argparse
import logging
import threading
import time
from pathlib import Path
from waitress import create_server
from booth import Booth, config, create_app

def main():
    parser = argparse.ArgumentParser(description="Run the local photo booth")
    parser.add_argument("--config", type=Path, default=Path(__file__).with_name("config.toml"))
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    cfg = config(args.config)
    booth = Booth(cfg)
    stop = threading.Event()
    def watch():
        next_backup = 0
        while not stop.is_set():
            try:
                booth.scan()
                if time.monotonic() >= next_backup:
                    booth.backup()
                    next_backup = time.monotonic() + cfg["backup_interval"]
            except Exception:
                logging.exception("Watcher error")
            stop.wait(cfg["poll_seconds"])
    watcher = threading.Thread(target=watch, daemon=True)
    watcher.start()
    print(f"Operator: http://127.0.0.1:{cfg['port']}", flush=True)
    print(f"Phone: {cfg['display_url']}/display/{booth.display_token}", flush=True)
    if cfg["public_url"].startswith("http://127."):
        print("Set public_url in config.toml to the laptop LAN IP before using a phone.", flush=True)
    gallery = create_server(create_app(booth, gallery_only=True), host="127.0.0.1", port=cfg["gallery_port"], threads=8)
    gallery_thread = threading.Thread(target=gallery.run, daemon=True)
    gallery_thread.start()
    print(f"Gallery-only tunnel target: http://127.0.0.1:{cfg['gallery_port']}", flush=True)
    print(f"USB display: http://127.0.0.1:{cfg['port']}/display/{booth.display_token}", flush=True)
    server = create_server(create_app(booth), host="0.0.0.0", port=cfg["port"], threads=8)
    try:
        server.run()
    finally:
        stop.set()
        watcher.join(timeout=5)
        booth.backup()
        gallery.close()
        server.close()

if __name__ == "__main__":
    main()
