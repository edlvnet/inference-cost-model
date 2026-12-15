# inference-cost-model

Cost per token — and the utilization you'd need for self-hosting to win — computed from
**published numbers only**. No benchmark rig, no vendor relationship, no private data.

Companion to the Blulama article *Why your inference bill has nothing to do with GPU price*.

```bash
python3 inference_cost.py --from-data          # reproduce the article's table
python3 inference_cost.py --gpu-hour 6.69 --gpus 8 --tps 87444 --api-price 1.06
python3 -m unittest discover -s tests -v      # verify the published figures
```

## The two identities

```
cost per 1M tokens = unit_hour_usd / (tokens_per_second × 3600) × 1,000,000

U*  =  unit_hour_usd × 1,000,000
       ────────────────────────────────────
       3,600 × tokens_per_second × api_price_per_1M
```

`tokens_per_second` is **sustained output throughput inside a stated latency limit**.
`U*` is the share of the machine you must keep busy before self-hosting beats buying tokens.
`U*` above 100% means it never wins.

## What it reproduces

| 8× B200, gpt-oss-120b (MLPerf v6.1) | Sustained output tok/s | $/1M output tokens at $6.69/GPU-hr |
|---|---|---|
| Server latency limit | 87,444 | **$0.17** |
| Interactive limit | 13,155 | **$1.13** |

Same silicon, same model, same rented hour. The latency promise alone moves cost per token **6.6×**.

Against per-token prices in the $0.61–$1.06/1M band, break-even sits at **16–28% sustained
utilization** under the Server limit — and is **unreachable** under the Interactive limit.

## Inputs

All figures, their periods and their source URLs live in [`data/published_inputs.json`](data/published_inputs.json):

- **Serving throughput** — MLCommons, MLPerf Inference v6.1 (Sept 2026)
- **Rental rate** — $6.69/GPU-hour as of 2026-10-24, from the break-even analysis that cites it
- **Capex, straight from the filings** — Amazon 10-Q ($77,259M, 3 months to 2026-09-30) and
  Microsoft 10-Q ($39,367M additions); Alphabet ($131,953M) and Meta ($83,055M) over nine months.
  **Do not sum these into one "quarterly" total** — the periods differ, and that arithmetic is how
  the widely-quoted `$201.9B combined quarter` number goes wrong.
- **Price decline** — Stanford AI Index 2025 ($20 → $0.07/1M tokens, 280×) and Epoch AI
  (9–900×/year by task; ~47%/quarter at fixed capability)
- **Utilization** — 10–50% for hyperscaler fleets (SOSP '26); 5% for Kubernetes fleets
  pre-optimization (Cast AI 2026 — a vendor survey, labelled as such); $0.086–$0.363/1M across
  configurations (ACM 2025); >80% GPU-cost saving from cost-aware autoscaling (Databricks)

## What this model does *not* tell you

- **Input tokens.** Everything is priced in output tokens; prefill is compute-bound and billed differently.
- **Latency you actually need.** `Θ` is only meaningful next to the TTFT/TPOT limits you sell. Change the limit, change the answer — that's the 6.6× in the table.
- **Retries, agent loops, human review.** One task is many calls; the invoice is per call. Cost per *solved* task needs a success rate this tool doesn't model.
- **Owned hardware.** `unit_hour_usd` is a rental. For owned gear, amortize capex + power + PUE + ops yourself and put that in `H`.
- **Utilization you will achieve.** `U*` is a requirement, not a forecast.

## License

Code MIT. Data compilation CC BY 4.0 — attribution: Blulama, `blulama.com`.
