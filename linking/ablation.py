"""Baselines, ablations and per-slice rates for the selected linking model, on held-out sessions.

`python -m linking.ablation <logs_dir> [--runs runs] [--seeds 5]`

Uses the configuration that model selection picks (`linking.experiments`: gradient boosting on the network
trace, rarity and the survey signals, no address, threshold 0.5) and reports, over five splits:

- B-cubed F1 and pair AUC on the test sessions for the full model and for the same model without the
  source-port signals, without the tool-version signals, and without both;
- the same-IP rule and two trivial clusterings (one cluster for all test sessions, one per session);
- the share of held-out same-person pairs the model links across agents, across sites and between an agent
  and the user's browser, and across the boundary of a user's second network (setting 4 against the rest).

Counts and rates only; no address is printed.
"""

from __future__ import annotations

import argparse
import warnings

import numpy as np
import pandas as pd

from infra.loader import load_logs
from linking.experiments import (
    FEATURE_SETS,
    add_extra,
    add_org,
    evaluate_part,
    fit_model,
    pair_masks,
    predict,
    split_sessions,
)
from linking.link import cluster_metrics
from linking.pairs import build_pairs, rarity_columns, value_shares
from linking.sessions import build_sessions

MODEL = "gboost"
THRESHOLD = 0.5
FULL = FEATURE_SETS["trace+rarity+extra"]
PORTS = ["same_net_port_parity", "same_net_port_range"]
VERSIONS = ["same_http_ua_full", "same_http_ua_version"]
# name -> (features, whether the version field's rarity is dropped too)
VARIANTS = {
    "selected model": (FULL, False),
    "without ports": ([f for f in FULL if f not in PORTS], False),
    "without tool versions": ([f for f in FULL if f not in VERSIONS], True),
    "without both": ([f for f in FULL if f not in PORTS + VERSIONS], True),
}
SLICES = ["cross_agent", "cross_site", "agent_browser"]
SECOND_NETWORK = "-s4-"


def trivial_scores(sessions: pd.DataFrame, keys) -> dict[str, float]:
    """B-cubed F1 of one cluster for all `keys` and of one cluster per session."""
    own = sessions.loc[sessions["session_key"].isin(keys)]
    one = pd.Series(0, index=own["session_key"])
    alone = pd.Series(range(len(own)), index=own["session_key"])
    return {
        "one cluster for all": cluster_metrics(own, one)["bcubed_f1"],
        "every session alone": cluster_metrics(own, alone)["bcubed_f1"],
    }


def boundary_mask(sessions: pd.DataFrame, pairs: pd.DataFrame) -> pd.Series:
    """Same-person pairs where exactly one session is from the second-network setting."""
    second = sessions.set_index("session_key")["run_id"].astype(str).str.contains(SECOND_NETWORK)
    a, b = pairs["a"].map(second).fillna(False), pairs["b"].map(second).fillna(False)
    return pairs["same_user"].astype(bool) & (a != b)


def run(sessions: pd.DataFrame, pairs: pd.DataFrame, seeds) -> dict:
    scores = {name: {"b3f1": [], "auc": []} for name in [*VARIANTS, "same-IP rule"]}
    trivial = {"one cluster for all": [], "every session alone": []}
    user = sessions.set_index("session_key")["label_user"]
    linked_counts = {k: [0, 0] for k in SLICES}
    boundary = {}
    for seed in seeds:
        part = split_sessions(sessions, seed)
        train_keys = part.index[part.eq("train")]
        shares = value_shares(sessions.loc[sessions["session_key"].isin(train_keys)])
        for name, (features, drop_version_rarity) in VARIANTS.items():
            used = {c: v for c, v in shares.items() if not (drop_version_rarity and c == "http_ua_version")}
            scored = pairs.assign(**rarity_columns(pairs, sessions, used))
            held = pair_masks(scored, part)
            prob = predict(fit_model(MODEL, scored.loc[held["train"]], features), scored, features)
            result = evaluate_part(sessions, scored, prob, held["test"], part, "test", THRESHOLD)
            scores[name]["b3f1"].append(result["b3f1"])
            scores[name]["auc"].append(result["auc"])
            if name != "selected model":
                continue
            linked = prob >= THRESHOLD
            same = scored["same_user"].astype(bool) & held["test"]
            for k in SLICES:
                mask = same & scored[k].astype(bool)
                linked_counts[k][0] += int((linked & mask).sum())
                linked_counts[k][1] += int(mask.sum())
            mask_b = boundary_mask(sessions, scored) & held["test"]
            for name_u in sorted(user.unique()):
                m = mask_b & scored["a"].map(user).eq(name_u)
                hit, n = boundary.get(name_u, (0, 0))
                boundary[name_u] = (hit + int((linked & m).sum()), n + int(m.sum()))
        held = pair_masks(pairs, part)
        result = evaluate_part(
            sessions, pairs, pairs["same_ip"].astype(float), held["test"], part, "test", THRESHOLD
        )
        scores["same-IP rule"]["b3f1"].append(result["b3f1"])
        scores["same-IP rule"]["auc"].append(result["auc"])
        for k, v in trivial_scores(sessions, part.index[part.eq("test")]).items():
            trivial[k].append(v)
    return {"scores": scores, "trivial": trivial, "slices": linked_counts, "boundary": boundary}


def report(out: dict) -> str:
    lines = [f"Linking on held-out test sessions ({MODEL}, threshold {THRESHOLD}; mean and sd over splits)"]
    for name, d in out["scores"].items():
        b, a = np.array(d["b3f1"]), np.array(d["auc"])
        lines.append(f"  {name:24s} B-cubed F1 {b.mean():.3f} +- {b.std():.3f}   pair AUC {a.mean():.3f}")
    for name, v in out["trivial"].items():
        lines.append(f"  {name:24s} B-cubed F1 {np.mean(v):.3f}")
    per_split = ", ".join(f"{v:.3f}" for v in out["scores"]["selected model"]["b3f1"])
    lines.append(f"  selected model per split: {per_split}")
    lines.append("Held-out same-person pairs linked by the selected model (scorings pooled over splits)")
    for k, (hit, n) in out["slices"].items():
        lines.append(f"  {k:24s} {hit}/{n} = {hit / n:.2f}" if n else f"  {k:24s} none")
    lines.append("Same-person pairs across the second-network boundary (setting 4 against the rest)")
    for u, (hit, n) in out["boundary"].items():
        lines.append(f"  {u:24s} {hit}/{n} = {hit / n:.2f}" if n else f"  {u:24s} none")
    return "\n".join(lines)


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
    print(report(run(sessions, pairs, range(args.seeds))))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
