import pandas as pd
import pytest

from linking.pairs import build_pairs
from linking.tests.helpers import session, sessions
from linking.text_signal import (
    TEXT_FEATURES,
    agreement_by_user,
    compare,
    session_texts,
    text_pair_features,
)


def _request(run_id, path, user="u", text=None, agent="claude"):
    return {
        "kind": "request",
        "run_id": run_id,
        "ts": 1.0,
        "client_ip": "192.0.2.8",
        "site": "s1",
        "path": path,
        "label_user": user,
        "label_agent": agent,
        "headers": [],
        "submitted_text": text,
    }


def test_session_texts_keys_agent_and_browser_and_drops_placeholder():
    logs = pd.DataFrame(
        [
            _request("r1", "/r/r1/"),
            _request("r1", "/r/r1/submit", text="  Two sentences.  "),
            _request("r2", "/r/r2/submit", text="Mine.", agent="browser"),
            _request("r3", "/r/r3/submit", text="YOUR_SUMMARY"),
            _request("r4", "/r/r4/submit", user="baseline", text="Script."),
        ]
    )
    features = pd.DataFrame({"http_ua": ["curl", "curl", "Mozilla/5.0 Chrome/158", "curl", "curl"]})
    texts = session_texts(logs, features=features)
    assert texts.to_dict("records") == [
        {"session_key": "r1#agent", "submitted_text": "Two sentences."},
        {"session_key": "r2#browser", "submitted_text": "Mine."},
    ]


def _predictions(rows: dict) -> pd.DataFrame:
    columns = ["p_m1", "p_m2", "provider_x", "provider_y"]
    return pd.DataFrame.from_dict(rows, orient="index", columns=columns)


def test_agreement_is_the_chance_two_draws_name_the_same_label():
    pairs = pd.DataFrame({"a": ["s1", "s1", "s1"], "b": ["s2", "s3", "none"]})
    predictions = _predictions(
        {"s1": [1.0, 0.0, 1.0, 0.0], "s2": [1.0, 0.0, 1.0, 0.0], "s3": [0.5, 0.5, 0.25, 0.75]}
    )
    features = text_pair_features(pairs, predictions)
    assert list(features.columns) == TEXT_FEATURES
    assert features.text_both.tolist() == [1.0, 1.0, 0.0]
    assert features.text_same_model.tolist() == pytest.approx([1.0, 0.5, 0.0])
    assert features.text_same_provider.tolist() == pytest.approx([1.0, 0.25, 0.0])


def test_compare_and_agreement_tables_run_on_toy_sessions():
    rows = [
        session(f"{user}{i}", user, signature=user, ip=f"192.0.2.{1 if user == 'u' else 2}")
        for user in ("u", "v")
        for i in range(6)
    ]
    toy = sessions(*rows)
    pairs = build_pairs(toy)
    vectors = {"u": [1, 0, 1, 0], "v": [0, 1, 0, 1]}
    predictions = _predictions({f"{user}{i}": vectors[user] for user in ("u", "v") for i in range(6)})
    pairs = pairs.join(text_pair_features(pairs, predictions))
    agreement = agreement_by_user(pairs)
    assert agreement.loc[True, "text_same_model"] == 1
    assert agreement.loc[False, "text_same_model"] == 0
    table = compare(toy, pairs, seeds=[0])
    assert set(table.index) == {"network", "network+2c"}
    assert table.loc["network+2c", "auc"] == pytest.approx(1.0)
