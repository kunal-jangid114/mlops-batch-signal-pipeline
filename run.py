import pandas as pd
import numpy as np
import yaml
import json
import argparse
import logging
import time
import sys


def write_error(output, version, msg):
    error_json = {
        "version": version,
        "status": "error",
        "error_message": msg
    }

    with open(output, "w") as f:
        json.dump(error_json, f, indent=4)

    print(json.dumps(error_json, indent=4))
    sys.exit(1)


def validate_config(config):
    required = ["seed", "window", "version"]

    for key in required:
        if key not in config:
            raise ValueError(f"Missing config key: {key}")


def validate_data(df):
    if df.empty:
        raise ValueError("Empty CSV")

    if "close" not in df.columns:
        raise ValueError("Missing close column")


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("--input", required=True)
    parser.add_argument("--config", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--log-file", required=True)

    args = parser.parse_args()

    logging.basicConfig(
        filename=args.log_file,
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s"
    )

    start_time = time.time()

    try:
        logging.info("Job Started")

        # Load config
        with open(args.config, "r") as f:
            config = yaml.safe_load(f)

        validate_config(config)

        seed = config["seed"]
        window = config["window"]
        version = config["version"]

        np.random.seed(seed)

        logging.info(
            f"Config loaded: seed={seed}, window={window}, version={version}"
        )

        # Load malformed CSV
        df = pd.read_csv(
            args.input,
            header=None,
            names=["raw"]
        )

        df = df["raw"].str.strip('"').str.split(",", expand=True)

        df.columns = [
            "timestamp",
            "open",
            "high",
            "low",
            "close",
            "volume_btc",
            "volume_usd"
        ]

        # Remove header row
        df = df.iloc[1:].reset_index(drop=True)

        # Convert close column to numeric
        df["close"] = pd.to_numeric(
            df["close"],
            errors="coerce"
        )

        validate_data(df)

        logging.info(f"Rows loaded: {len(df)}")

        # Rolling mean
        logging.info("Calculating rolling mean")

        df["rolling_mean"] = (
            df["close"]
            .rolling(window=window)
            .mean()
        )

        # Signal generation
        logging.info("Generating signals")

        df["signal"] = (
            df["close"] > df["rolling_mean"]
        ).astype(int)

        signal_rate = float(df["signal"].mean())

        latency_ms = int(
            (time.time() - start_time) * 1000
        )

        metrics = {
            "version": version,
            "rows_processed": int(len(df)),
            "metric": "signal_rate",
            "value": round(signal_rate, 4),
            "latency_ms": latency_ms,
            "seed": seed,
            "status": "success"
        }

        with open(args.output, "w") as f:
            json.dump(metrics, f, indent=4)

        logging.info(f"Metrics: {metrics}")
        logging.info("Job Completed Successfully")

        print(json.dumps(metrics, indent=4))

    except Exception as e:
        logging.exception(str(e))

        version = "v1"

        try:
            version = config.get("version", "v1")
        except Exception:
            pass

        write_error(
            args.output,
            version,
            str(e)
        )


if __name__ == "__main__":
    main()
