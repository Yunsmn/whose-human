import pandas as pd

from linking.network_change import slices


def test_slices_split_same_user_pairs_by_address_and_flag_shared_address_false_links():
    sessions = pd.DataFrame({"session_key": ["a1", "a2", "a3", "b1"], "label_user": ["u", "u", "u", "v"]})
    pairs = pd.DataFrame(
        {
            "a": ["a1", "a1", "a2", "a1"],
            "b": ["a2", "a3", "a3", "b1"],
            "same_user": [True, True, True, False],
            "same_ip": [True, False, False, True],
        }
    )
    masks = slices(sessions, pairs)
    assert masks["u: across an address change"].tolist() == [False, True, True, False]
    assert masks["u: on one address"].tolist() == [True, False, False, False]
    assert masks["different users sharing an address (false links)"].tolist() == [False, False, False, True]
    assert "v: across an address change" not in masks
