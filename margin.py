#!/usr/bin/env python3
"""Gross-margin arithmetic for AI products.

Gross margin is set by cost per task divided by price per task. This tool makes the
calls-per-task term explicit, because that is the term that quietly collapses margins
once a feature becomes agentic.

    cost per call = (input_tokens  × $/1M input  + output_tokens × $/1M output) / 1e6
    cost per task = cost per call × calls per task
    gross margin  = 1 - cost per task / price per task

All prices you feed this are published list prices. The arithmetic is ours.
stdlib only.
"""
from __future__ import annotations

import argparse
import json


def cost_per_call(input_tokens: float, output_tokens: float,
                  input_price_per_m: float, output_price_per_m: float) -> float:
    return (input_tokens * input_price_per_m + output_tokens * output_price_per_m) / 1_000_000


def cost_per_task(call: float, calls_per_task: float) -> float:
    return call * calls_per_task


def gross_margin(cost_task: float, price_task: float) -> float:
    """Fractional gross margin attributable to inference (1.0 == 100%)."""
    if price_task <= 0:
        raise ValueError("price_task must be positive")
    return 1.0 - cost_task / price_task


def revenue_to_inference(price_task: float, cost_task: float) -> float:
    return price_task / cost_task


def _table(input_tokens, output_tokens, in_price, out_price, price, cache_share, cache_discount):
    call = cost_per_call(input_tokens, output_tokens, in_price, out_price)
    cached_call = cost_per_call(
        input_tokens * (1 - cache_share), output_tokens, in_price, out_price
    ) + cost_per_call(input_tokens * cache_share, 0, in_price * cache_discount, out_price)
    print(f"per call: ${call:.4f}  (cached: ${cached_call:.4f} at {cache_share:.0%} prefix reuse, "
          f"input billed at {cache_discount:.0%})\n")
    head = f"{'calls/task':>11}{'cost/task':>12}{'GM':>8}{'rev:cost':>10}{'GM cached':>11}"
    print(head); print("-" * len(head))
    for calls in (1, 2, 4, 8, 16):
        t = cost_per_task(call, calls)
        tc = cost_per_task(cached_call, calls)
        print(f"{calls:>11}{t:>12.4f}{gross_margin(t, price):>8.0%}"
              f"{revenue_to_inference(price, t):>9.1f}x{gross_margin(tc, price):>11.0%}")
    print(f"\nprice needed for 75% GM at 8 calls/task: "
          f"${cost_per_task(call, 8) / 0.25:.2f}/task")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--input-tokens", type=float, default=12_000, help="prompt tokens per model call")
    p.add_argument("--output-tokens", type=float, default=800, help="completion tokens per model call")
    p.add_argument("--input-price", type=float, default=3.0, help="$ per 1M input tokens")
    p.add_argument("--output-price", type=float, default=15.0, help="$ per 1M output tokens")
    p.add_argument("--price", type=float, default=0.85, help="$ charged per task")
    p.add_argument("--cache-share", type=float, default=0.60, help="share of prompt served from cache")
    p.add_argument("--cache-discount", type=float, default=0.10, help="cached input billed at this fraction")
    p.add_argument("--json", action="store_true")
    a = p.parse_args(argv)

    call = cost_per_call(a.input_tokens, a.output_tokens, a.input_price, a.output_price)
    if a.json:
        out = {"cost_per_call": round(call, 6), "price_per_task": a.price, "rows": [
            {"calls_per_task": c, "cost_per_task": round(cost_per_task(call, c), 6),
             "gross_margin": round(gross_margin(cost_per_task(call, c), a.price), 4)}
            for c in (1, 2, 4, 8, 16)]}
        print(json.dumps(out, indent=2))
        return 0

    _table(a.input_tokens, a.output_tokens, a.input_price, a.output_price,
           a.price, a.cache_share, a.cache_discount)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
