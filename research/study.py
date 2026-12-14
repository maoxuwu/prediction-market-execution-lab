"""Aggregate diagnostics for the frozen PolyOrderbooks experiment. See docs/archive.md."""

import argparse
from collections import Counter
from datetime import datetime, timezone
from decimal import Decimal as D, localcontext
import json
from pathlib import Path

from .archive import SECOND, Market, load
from .logging import diagnostics
from .sweep import Pair, Setting, effect, observe

LAGS = {f"lag_{n}": Setting(lag=n) for n in (0, 1, 3, 5)}
CLOCKS = {f"lead_{t}": Setting(lead=t) for t in (105, 110, 115, 125, 130, 135)}
CASES = {
    **LAGS, "age_0": Setting(age=0), "age_5": Setting(age=5),
    "cushion_0": Setting(cushion=D(0)), "cushion_5c": Setting(cushion=D("0.05")),
    "lead_60": Setting(lead=60), "down": Setting(side="Down"), **CLOCKS,
}


def ratio(top, bottom):
    return round(D(top) / bottom, 9) if bottom else None


def summary(pairs: list[Pair]) -> dict:
    seen = [effect(p) for p in pairs if p.comparable]
    n = len(seen)
    known = sum(p.extra > 0 for p in pairs)
    requested = sum(x.requested for x in seen)
    retained = sum((x.additional for x in seen), D(0))
    summed = sum(x.additional / x.requested for x in seen)
    positive = sum(x.additional > 0 for x in seen)
    full = sum(x.additional == x.requested for x in seen)
    error = sum((x.debit - x.lower for x in seen), D(0))
    models = {}
    for i, name in enumerate(("prefix", "separate")):
        compatible = [x for x in seen if x.small_ok[i]]
        models[name] = {
            "small_failed": n - len(compatible),
            "small_compatible": len(compatible),
            "large_failed_after_small_ok": sum(not x.large_ok[i] for x in compatible),
        }
    return {
        "markets": len(pairs),
        "decisions": dict(Counter(p.decision.status for p in pairs)),
        "arrivals": dict(Counter(p.arrival.status for p in pairs)),
        "empty_decision_asks": sum(p.request is not None and not p.decision.asks for p in pairs),
        "valid_pairs": sum(p.paired for p in pairs),
        "known_expansions": known,
        "expansion_arrivals": dict(Counter(p.arrival.status for p in pairs if p.extra)),
        "evaluable": n,
        "empty_expansion_arrivals": sum(p.comparable and not p.arrival.asks for p in pairs),
        "observed_gap_us": dict(Counter(x.gap_us for x in seen)),
        "none": n - positive, "partial": positive - full, "full": full,
        "mean_retention": ratio(summed, n),
        "missing_arrival_bounds": [ratio(summed, known), ratio(summed + known - n, known)],
        "extra_requested": requested, "extra_visible": retained,
        "volume_retention": ratio(retained, requested),
        **models,
        "positive": positive,
        "above_marginal": sum(x.debit > x.lower for x in seen),
        "extra_cost": sum((x.debit for x in seen), D(0)),
        "cost_above_marginal": error,
        "cents_per_extra_share": ratio(100 * error, retained),
    }


def common_cases(observations, keys):
    common = [slug for slug in observations["lag_3"]
              if all(observations[k][slug].comparable for k in keys)]
    return {k: summary([observations[k][slug] for slug in common]) for k in keys}


def study(markets: dict[str, Market]) -> dict:
    observations = {k: {slug: observe(m, setting) for slug, m in markets.items()}
                    for k, setting in CASES.items()}
    primary = observations["lag_3"]
    groups = {}
    for slug, m in markets.items():
        time = datetime.fromtimestamp(m.end // SECOND - CASES["lag_3"].lead, timezone.utc)
        date = time.date().isoformat()
        tags = {"term": m.term, "coin": m.coin, "date": date,
                "period": "early" if date < "2026-08-23" else "late"}
        for dim, key in tags.items():
            groups.setdefault(dim, {}).setdefault(key, set()).add(slug)

    def subset(slugs):
        return summary([primary[s] for s in sorted(slugs)])

    def gap(pair):
        return pair.arrival.stamp - pair.decision.stamp

    fresh = [slug for slug in primary if all(observations[k][slug].comparable for k in LAGS)
             and gap(observations["lag_1"][slug]) > 0]
    return {
        "source": "PolyOrderbooks v1.0.1 | doi:10.5281/zenodo.22084977 | CC BY 4.0",
        "transformation": "Scheduled as-of selections and simulated gross ask sweeps. No executions.",
        "primary": "lag_3",
        "settings": {k: summary(list(values.values())) for k, values in observations.items()},
        "same_markets_by_lag": common_cases(observations, list(LAGS)),
        "same_markets_by_clock": common_cases(observations, [*CLOCKS, "lag_3"]),
        "by": {dim: {key: subset(ids) for key, ids in partition.items()}
               for dim, partition in groups.items()},
        "without": {dim: {key: subset(primary.keys() - ids) for key, ids in groups[dim].items()}
                    for dim in ("coin", "date")},
        "exploratory": {
            "logging": diagnostics(list(primary.values())),
            "logging_by_period": {k: diagnostics([primary[i] for i in sorted(ids)])
                                  for k, ids in groups["period"].items()},
            "gap_3s": summary([p for p in primary.values() if p.comparable and gap(p) == 3 * SECOND]),
            "fresh_lag_1": {k: summary([observations[k][s] for s in fresh]) for k in LAGS},
        },
    }


def brief(report):
    print(report["source"])
    print(report["transformation"])
    print("case          known  usable  none  partial  full  mean d/E  sum(d)/sum(E)")
    for name in CASES:
        row = report["settings"][name]
        counts = " ".join(f"{row[k]:6}" for k in ("known_expansions", "evaluable", "none",
                                                  "partial", "full"))
        print(f"{name:12} {counts}  {row['mean_retention']}  {row['volume_retention']}")
    print("Primary comparison (lag_3)")
    print(json.dumps(report["settings"]["lag_3"], default=str, sort_keys=True, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="directory with the three local Parquet files")
    parser.add_argument("--json", action="store_true", help="include all strata as aggregate JSON")
    args = parser.parse_args()
    leads = sorted({t for s in CASES.values() for t in (s.lead, s.lead - s.lag)})
    try:
        with localcontext() as ctx:
            ctx.prec = 48
            report = study(load(args.directory, leads))
    except (ImportError, OSError, ValueError) as err:
        parser.error(f"{err}. See docs/archive.md for inputs and installation.")
    if args.json:
        print(json.dumps(report, default=str, sort_keys=True, indent=2))
    else:
        brief(report)


if __name__ == "__main__":
    main()
