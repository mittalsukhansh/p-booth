import argparse
import logging
import threading
from pathlib import Path
from waitress import serve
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
        while not stop.is_set():
            try:
                booth.scan()
            except Exception:
                logging.exception("Watcher error")
            stop.wait(cfg["poll_seconds"])
    watcher = threading.Thread(target=watch, daemon=True)
    watcher.start()
    print(f"Operator: http://127.0.0.1:{cfg['port']}", flush=True)
    print(f"Phone: {cfg['public_url']}/display/{booth.display_token}", flush=True)
    if cfg["public_url"].startswith("http://127."):
        print("Set public_url in config.toml to the laptop LAN IP before using a phone.", flush=True)
    try:
        serve(create_app(booth), host="0.0.0.0", port=cfg["port"], threads=8)
    finally:
        stop.set()
        watcher.join(timeout=5)

if __name__ == "__main__":
    main()
