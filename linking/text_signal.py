"""Model prediction as a linking signal.

A session that submitted a summary also tells the site which model wrote it: the model classifier turns the
text into a probability vector over our six models and a two-way provider vector. Two sessions of one user
often run the same model, because people keep their agent's default, so agreement of the two vectors is
evidence for the same user, like the tool versions in the User-Agent. It is coarse: everyone on one default
model agrees, and a user who switches agents or models disagrees with themself.

Three steps; only the second needs the GPU environment of `model/sun_classifier` (the classifier itself):

    python -m linking.text_signal export <vm_logs_dir> --runs runs   # submitted text per session (private)
    <sun-cls python> -m model.sun_classifier.predict data/corpus/agent/t3-session-texts.csv \\
        --id-column session_key
    python -m linking.text_signal evaluate <vm_logs_dir> --runs runs  # network trace with and without
                                                                       # model predictions

The pair features are the probability that the two sessions' texts come from the same provider (and the same
model) if each was drawn from its vector, the dot product, and whether both sessions have text at all. A
session without text gets no prediction, and its pairs get 0 for both agreements and `text_both` = 0.
Browser sessions carry the user's own summary: the classifier scores it like any text, and the model
learns how much a human text's vector is worth. Prints counts and rates only; the text never leaves
`data/`.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from infra.loader import load_logs
from linking.link import cluster, cluster_metrics, cross_val_scores, evaluate
from linking.pairs import NETWORK_FEATURES, build_pairs
from linking.sessions import _requests_with_features, build_sessions

TEXTS_PATH = Path("data/corpus/agent/t3-session-texts.csv")
PREDICTIONS_PATH = Path("data/predictions/2c/t3-session-texts-short-ids.csv")
PLACEHOLDER = "YOUR_SUMMARY"
TEXT_FEATURES = ["text_both", "text_same_provider", "text_same_model"]
FEATURE_SETS = {"network": NETWORK_FEATURES, "network+2c": NETWORK_FEATURES + TEXT_FEATURES}


def track3(logs: pd.DataFrame) -> pd.DataFrame:
    return logs.loc[logs["run_id"].astype(str).str.contains("-t3-")]


def session_texts(logs: pd.DataFrame, features: pd.DataFrame | None = None) -> pd.DataFrame:
    """One row per submitted text: the session it belongs to (agent or browser part of its run) and the text.

    The session key is built as in `linking.sessions`, from the same per-request features, so the rows join
    back to `build_sessions`. The literal placeholder of the GET fallback is not a text."""
    requests = _requests_with_features(logs, features)
    raw = logs.loc[logs["kind"].eq("request")].reset_index(drop=True)
    text = raw["submitted_text"] if "submitted_text" in raw else pd.Series(None, index=raw.index)
    requests = requests.assign(submitted_text=text.to_numpy())
    keep = (
        requests["run_id"].notna()
        & requests["label_user"].notna()
        & requests["label_user"].ne("baseline")
        & requests["submitted_text"].notna()
    )
    rows = requests.loc[keep].copy()
    rows["submitted_text"] = rows["submitted_text"].astype(str).str.strip()
    rows = rows.loc[rows["submitted_text"].ne("") & rows["submitted_text"].ne(PLACEHOLDER)]
    keys = rows["run_id"].astype(str) + np.where(rows["is_browser"], "#browser", "#agent")
    return pd.DataFrame({"session_key": keys.to_numpy(), "submitted_text": rows["submitted_text"].to_numpy()})


def load_predictions(path: Path | str) -> pd.DataFrame:
    """The classifier's per-id output (`predict.py ... -ids.csv`) by session key: `p_<model>` and
    `provider_<name>`.
    """
    frame = pd.read_csv(path, dtype={"id": str})
    columns = [c for c in frame.columns if c.startswith(("p_", "provider_"))]
    return frame.set_index("id")[columns]


def text_pair_features(pairs: pd.DataFrame, predictions: pd.DataFrame) -> pd.DataFrame:
    """Agreement of two sessions' classifier vectors: P(same provider), P(same model), and whether
    both had text.

    For two independent draws from vectors p and q, the chance they name the same label is the dot product
    p . q: 1 when both are certain of one label, 1/k when both are uniform over k labels."""
    model_cols = [c for c in predictions.columns if c.startswith("p_")]
    provider_cols = [c for c in predictions.columns if c.startswith("provider_")]
    left = predictions.reindex(pairs["a"]).to_numpy(dtype=float)
    right = predictions.reindex(pairs["b"]).to_numpy(dtype=float)
    both = ~(np.isnan(left).any(axis=1) | np.isnan(right).any(axis=1))
    index = {c: i for i, c in enumerate(predictions.columns)}

    def agreement(columns: list[str]) -> np.ndarray:
        positions = [index[c] for c in columns]
        values = (left[:, positions] * right[:, positions]).sum(axis=1)
        return np.where(both, values, 0.0)

    return pd.DataFrame(
        {
            "text_both": both.astype(float),
            "text_same_provider": agreement(provider_cols),
            "text_same_model": agreement(model_cols),
        },
        index=pairs.index,
    )


def compare(
    sessions: pd.DataFrame, pairs: pd.DataFrame, seeds=range(5), threshold: float = 0.5
) -> pd.DataFrame:
    """Network trace alone against network trace plus model predictions, with the linking model's
    cross-validated logistic regression.

    Every pair is scored by a model trained on neither of its sessions. Mean over seeds of the pair AUC (all
    pairs, pairs where both sessions have text, and pairs of different agents) and of B-cubed F1."""
    rows = []
    for seed in seeds:
        for name, features in FEATURE_SETS.items():
            scores = cross_val_scores(sessions, pairs, features=features, seed=seed)
            table = evaluate(pairs, scores, threshold).set_index("slice")
            with_text = pairs["text_both"].astype(bool)
            text_table = evaluate(pairs.loc[with_text], scores.loc[with_text], threshold).set_index("slice")
            metrics = cluster_metrics(sessions, cluster(sessions, pairs, scores, threshold))
            rows.append(
                {
                    "features": name,
                    "seed": seed,
                    "auc": table.loc["all", "auc"],
                    "auc_both_text": text_table.loc["all", "auc"],
                    "auc_cross_agent": table.loc["cross_agent", "auc"],
                    "recall_ip_changed": table.loc["ip_changed", "recall"],
                    "bcubed_f1": metrics["bcubed_f1"],
                    "adjusted_rand": metrics["adjusted_rand"],
                }
            )
    return pd.DataFrame(rows).groupby("features").mean(numeric_only=True).drop(columns="seed")


def agreement_by_user(pairs: pd.DataFrame) -> pd.DataFrame:
    """Mean provider and model agreement on pairs where both have text, same user against different users."""
    subset = pairs.loc[pairs["text_both"].astype(bool)]
    table = subset.groupby("same_user")[["text_same_provider", "text_same_model"]].mean()
    table.insert(0, "n_pairs", subset.groupby("same_user").size())
    return table


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Model prediction as a user-linking signal")
    parser.add_argument("step", choices=["export", "evaluate"])
    parser.add_argument("logs_dir")
    parser.add_argument("--runs", default="runs")
    parser.add_argument("--texts", default=str(TEXTS_PATH))
    parser.add_argument("--predictions", default=str(PREDICTIONS_PATH))
    parser.add_argument("--seeds", type=int, default=5)
    args = parser.parse_args(argv)
    logs = track3(load_logs(args.logs_dir, runs_dir=args.runs))
    if args.step == "export":
        texts = session_texts(logs)
        Path(args.texts).parent.mkdir(parents=True, exist_ok=True)
        texts.to_csv(args.texts, index=False)
        print(f"{len(texts)} texts from {texts.session_key.nunique()} sessions -> {args.texts}")
        return 0
    sessions = build_sessions(logs).reset_index(drop=True)
    pairs = build_pairs(sessions)
    pairs = pairs.join(text_pair_features(pairs, load_predictions(args.predictions)))
    n_text = int(sessions.session_key.isin(load_predictions(args.predictions).index).sum())
    print(f"Sessions: {len(sessions)} ({n_text} with a model prediction); pairs: {len(pairs)}")
    print("\nAgreement of the classifier vectors, pairs where both sessions have text:")
    print(agreement_by_user(pairs).to_string(float_format=lambda v: f"{v:.3f}"))
    print(f"\nCross-validated logistic regression, mean over {args.seeds} seeds:")
    print(compare(sessions, pairs, range(args.seeds)).to_string(float_format=lambda v: f"{v:.3f}"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
