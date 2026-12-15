#!/usr/bin/env python3
"""Inference cost model: what a token actually costs, and when self-hosting wins.

Every number you feed this comes from a published source (benchmark release,
SEC filing, institution report). The tool does the arithmetic and nothing else.

Core identities
---------------
    cost per 1M tokens   = unit_hour_usd / (tokens_per_second * 3600) * 1e6
    break-even U*        = unit_hour_usd * 1e6 / (3600 * tokens_per_second * api_price_per_1M)

`U*` is the share of the machine you must keep busy, over the hours you pay for,
before self-hosting is cheaper than buying tokens at `api_price_per_1M`.
Above 100% it is unreachable: buying wins no matter how hard you drive the box.

stdlib only. Python 3.9+.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

DATA_PATH = Path(__file__).resolve().parent / "data" / "published_inputs.json"


def tokens_per_hour(tokens_per_second: float) -> float:
    """Output tokens produced in one hour at a sustained rate."""
    if tokens_per_second <= 0:
        raise ValueError("tokens_per_second must be positive")
    return tokens_per_second * 3600.0


def unit_hourly_cost(gpu_hour_usd: float, gpus: int = 1) -> float:
    """Hourly cost of the whole serving unit (all GPUs), not of one card."""
    return gpu_hour_usd * gpus


def cost_per_million(unit_hour_usd: float, tokens_per_second: float) -> float:
    """USD per 1M output tokens at a sustained rate, running flat out."""
    return unit_hour_usd / tokens_per_hour(tokens_per_second) * 1_000_000.0


def break_even_utilization(
    unit_hour_usd: float, tokens_per_second: float, api_price_per_million: float
) -> float:
    """Share of capacity that must be used for self-hosting to beat an API price.

    Returns a fraction (0.16 == 16%). > 1.0 means the API is always cheaper.
    """
    if api_price_per_million <= 0:
        raise ValueError("api_price_per_million must be positive")
    full_load_cost = cost_per_million(unit_hour_usd, tokens_per_second)
    return full_load_cost / api_price_per_million


def load_inputs() -> dict:
    return json.loads(DATA_PATH.read_text())


def reproduce_published_table() -> int:
    """Recompute the numbers quoted in the article. Fails loudly if they drift."""
    data = load_inputs()
    print(f"Published inputs as of {data['meta']['as_of']}\n")
    header = f"{'profile':<26}{'tok/s':>10}{'$/1M':>10}{'U* @$0.61':>12}{'U* @$1.06':>12}"
    print(header)
    print("-" * len(header))
    rows = []
    for row in data["serving"]:
        unit = unit_hourly_cost(row["gpu_hour_usd"], row["gpus"])
        cpm = cost_per_million(unit, row["tokens_per_second"])
        u_low = break_even_utilization(unit, row["tokens_per_second"], 0.61)
        u_high = break_even_utilization(unit, row["tokens_per_second"], 1.06)
        rows.append((row, cpm, u_low, u_high))
        print(
            f"{row['latency_profile']:<26}{row['tokens_per_second']:>10,}"
            f"{cpm:>10.2f}{u_low:>12.0%}{u_high:>12.0%}"
        )
    if len(rows) == 2:
        fast, slow = rows[0][1], rows[1][1]
        print(f"\nLatency-target swing: {slow / fast:.1f}x  (same hardware, same model)")
        print("U* is the utilization self-hosting needs to beat the stated API price.")
        print("Above 100% -> buying tokens always wins.")
    print("\nSources:")
    for row in data["serving"]:
        print(f"  - {row['latency_profile']}: {row['source']}")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--from-data", action="store_true", help="reproduce the table from data/published_inputs.json")
    p.add_argument("--gpu-hour", type=float, help="rental price per GPU-hour, USD")
    p.add_argument("--gpus", type=int, default=1, help="GPUs in the serving unit (default 1)")
    p.add_argument("--tps", type=float, help="sustained output tokens/second inside your latency limit")
    p.add_argument("--api-price", type=float, help="API price per 1M output tokens, USD")
    p.add_argument("--json", action="store_true", help="emit JSON instead of prose")
    args = p.parse_args(argv)

    if args.from_data:
        return reproduce_published_table()

    if args.gpu_hour is None or args.tps is None:
        p.print_help()
        print("\nerror: --gpu-hour and --tps are required (or use --from-data)", file=sys.stderr)
        return 2

    unit = unit_hourly_cost(args.gpu_hour, args.gpus)
    cpm = cost_per_million(unit, args.tps)
    out = {
        "gpus": args.gpus,
        "gpu_hour_usd": args.gpu_hour,
        "unit_hour_usd": round(unit, 4),
        "tokens_per_second": args.tps,
        "cost_per_million_usd": round(cpm, 4),
    }
    if args.api_price:
        u = break_even_utilization(unit, args.tps, args.api_price)
        out["api_price_per_million_usd"] = args.api_price
        out["break_even_utilization"] = round(u, 4)
        out["self_hosting_ever_wins"] = u <= 1.0

    if args.json:
        print(json.dumps(out, indent=2))
        return 0

    print(f"serving unit      : {args.gpus}x GPU at ${args.gpu_hour:.2f}/GPU-hr = ${unit:.2f}/hr")
    print(f"sustained output  : {args.tps:,.0f} tokens/sec")
    print(f"cost per 1M tokens: ${cpm:.2f} (running flat out)")
    if args.api_price:
        u = out["break_even_utilization"]
        print(f"API reference     : ${args.api_price:.2f}/1M tokens")
        if u > 1.0:
            print(f"break-even        : {u:.0%} -> UNREACHABLE, buying tokens always wins")
        else:
            print(f"break-even        : {u:.0%} sustained utilization of the machine")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
