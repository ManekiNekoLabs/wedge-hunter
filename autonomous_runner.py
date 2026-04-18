from __future__ import annotations

import logging
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from apscheduler.schedulers.background import BackgroundScheduler

from wedgehunter.config import load_config
from wedgehunter.notify import send_daily_summary
from wedgehunter.quiet_loggers import quiet_yfinance_and_deps
from wedgehunter.scanner import RESULTS_CSV_NAME, run_scan


def setup_logging(level: str) -> None:
    Path("logs").mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s | %(levelname)s | %(message)s",
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler("logs/wedgehunter.log", encoding="utf-8"),
        ],
    )
    quiet_yfinance_and_deps()


def main() -> None:
    config = load_config()
    setup_logging(config["runtime"].get("log_level", "INFO"))
    scheduler = BackgroundScheduler(timezone="UTC")

    def scan_job() -> None:
        logging.info("Starting scheduled scan at %s", datetime.now(timezone.utc).isoformat())
        run_scan(config)

    def telegram_job() -> None:
        output_csv = Path(config["runtime"]["output_dir"]) / RESULTS_CSV_NAME
        if output_csv.exists():
            df = pd.read_csv(output_csv)
        else:
            df = run_scan(config)
        send_daily_summary(config["telegram"], df)

    scan_every_hours = int(config["schedule"].get("scan_every_hours", 4))
    summary_hour_utc = int(config["telegram"].get("daily_summary_hour_utc", 20))
    scheduler.add_job(scan_job, "interval", hours=scan_every_hours, id="scan_job", replace_existing=True)
    scheduler.add_job(telegram_job, "cron", hour=summary_hour_utc, minute=0, id="telegram_job", replace_existing=True)
    scheduler.start()

    logging.info(
        "Running initial full scan now (blocks until done). After that, APScheduler runs every %sh — idle between runs means zero REST calls on Massive/Polygon.",
        scan_every_hours,
    )
    scan_job()

    scan_job_obj = scheduler.get_job("scan_job")
    if scan_job_obj and getattr(scan_job_obj, "next_run_time", None):
        logging.info(
            "Next automatic scan: %s (dashboard 'Run Scan Now' also triggers a scan).",
            scan_job_obj.next_run_time,
        )
    logging.info("WedgeHunter autonomous runner ready (initial scan complete).")
    try:
        while True:
            time.sleep(30)
    except KeyboardInterrupt:
        logging.info("Shutdown signal received.")
    finally:
        scheduler.shutdown(wait=False)


if __name__ == "__main__":
    main()

