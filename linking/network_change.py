"""The selected linking model on the hard slices: a change of network, and different users behind one address.

`python -m linking.network_change <logs_dir> [--runs runs] [--seeds 5]`

Scores the configuration that model selection picks (`linking.experiments`: gradient boosting on the network
trace, rarity and the survey signals, no address, threshold 0.5) on held-out pairs of five splits, and reports
the share of pairs it links in each slice: same-user pairs across a change of address (per user), the same
users' pairs on one address for comparison, and different-user pairs that share an address. Counts only.
"""

from __future__ import annotations

import argparse
import warnings

import pandas as pd

from infra.loader import load_logs
from linking.experiments import (
    FEATURE_SETS,
    add_extra,
    add_org,
    fit_model,
    pair_masks,
    predict,
    split_sessions,
)
from linking.pairs import build_pairs, rarity_columns, value_shares
from linking.sessions import build_sessions

FEATURES = "trace+rarity+extra"
MODEL = "gboost"
THRESHOLD = 0.5


def slices(sessions: pd.DataFrame, pairs: pd.DataFrame) -> dict[str, pd.Series]:
    """Boolean pair masks: per user, same-user pairs across an address change and on one address."""
    user = sessions.set_index("session_key")["label_user"]
    owner = pairs["a"].map(user)
    same_user = pairs["same_user"].astype(bool)
    same_ip = pairs["same_ip"].astype(bool)
    masks = {}
    for name in sorted(user.unique()):
        across = same_user & owner.eq(name) & ~same_ip
        if across.any():
            masks[f"{name}: across an address change"] = across
            masks[f"{name}: on one address"] = same_user & owner.eq(name) & same_ip
    masks["different users sharing an address (false links)"] = ~same_user & same_ip
    return masks


def linked_shares(sessions: pd.DataFrame, pairs: pd.DataFrame, seeds) -> pd.DataFrame:
    masks = slices(sessions, pairs)
    features = FEATURE_SETS[FEATURES]
    counts = {name: [0, 0] for name in masks}
    for seed in seeds:
        part = split_sessions(sessions, seed)
        shares = value_shares(sessions.loc[sessions.session_key.isin(part.index[part.eq("train")])])
        scored = pairs.assign(**rarity_columns(pairs, sessions, shares))
        held_out = pair_masks(scored, part)
        model = fit_model(MODEL, scored.loc[held_out["train"]], features)
        linked = predict(model, scored, features) >= THRESHOLD
        for name, mask in masks.items():
            test = mask & held_out["test"]
            counts[name][0] += int((linked & test).sum())
            counts[name][1] += int(test.sum())
    rows = [
        {
            "slice": name,
            "pairs": int(masks[name].sum()),
            "scored_over_splits": n,
            "linked": hit / n if n else float("nan"),
        }
        for name, (hit, n) in counts.items()
    ]
    return pd.DataFrame(rows)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("logs_dir")
    parser.add_argument("--runs", default="runs")
    parser.add_argument("--seeds", type=int, default=5)
    args = parser.parse_args(argv)
    warnings.filterwarnings("ignore")
    logs = load_logs(args.logs_dir, runs_dir=args.runs)
    t3 = logs.loc[logs["run_id"].astype(str).str.contains("-t3-")]
    sessions = build_sessions(t3).reset_index(drop=True)
    pairs = add_extra(t3, sessions, add_org(sessions, build_pairs(sessions)))
    print(
        f"Selected model ({MODEL}, {FEATURES}, no address, threshold {THRESHOLD}); "
        f"test pairs of {args.seeds} splits"
    )
    table = linked_shares(sessions, pairs, range(args.seeds))
    print(table.to_string(index=False, float_format=lambda v: f"{v:.2f}"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
