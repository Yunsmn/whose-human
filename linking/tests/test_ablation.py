import pandas as pd

from linking.ablation import boundary_mask, trivial_scores


def test_trivial_scores_one_cluster_and_singletons():
    sessions = pd.DataFrame({"session_key": ["a1", "a2", "b1", "b2"], "label_user": ["u", "u", "v", "v"]})
    scores = trivial_scores(sessions, ["a1", "a2", "b1", "b2"])
    # one cluster: precision 0.5 per session, recall 1 -> F1 2/3; singletons: precision 1, recall 0.5 -> 2/3
    assert round(scores["one cluster for all"], 3) == round(2 / 3, 3)
    assert round(scores["every session alone"], 3) == round(2 / 3, 3)


def test_boundary_mask_keeps_same_person_pairs_across_the_second_network():
    sessions = pd.DataFrame(
        {
            "session_key": ["x1", "x4", "y1"],
            "run_id": ["c-t3-codex-site1-s1-001", "c-t3-codex-site1-s4-001", "b-t3-codex-site1-s1-001"],
        }
    )
    pairs = pd.DataFrame(
        {"a": ["x1", "x1", "x4"], "b": ["x4", "y1", "y1"], "same_user": [True, False, False]}
    )
    assert boundary_mask(sessions, pairs).tolist() == [True, False, False]
