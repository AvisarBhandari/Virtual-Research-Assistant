from app.services.rank_fusion import reciprocal_rank_fusion


def ids(fused):
    return [item for item, _ in fused]


def test_an_item_both_lists_like_beats_each_lists_own_favourite():
    keyword = ["a", "x", "y"]
    vector = ["b", "x", "y"]

    fused = reciprocal_rank_fusion([keyword, vector])

    assert ids(fused)[0] == "x"          # 2nd in both beats 1st in only one


def test_items_found_by_only_one_method_are_kept():
    fused = reciprocal_rank_fusion([["a", "b"], ["c"]])

    assert set(ids(fused)) == {"a", "b", "c"}


def test_scores_follow_the_formula():
    fused = dict(reciprocal_rank_fusion([["a", "b"], ["b", "a"]], k=60))

    expected = 1 / 61 + 1 / 62
    assert abs(fused["a"] - expected) < 1e-12
    assert abs(fused["b"] - expected) < 1e-12


def test_ties_are_broken_by_first_appearance():
    fused = reciprocal_rank_fusion([["a", "b"], ["b", "a"]])

    assert ids(fused) == ["a", "b"]


def test_no_rankings_give_nothing():
    assert reciprocal_rank_fusion([]) == []
    assert reciprocal_rank_fusion([[], []]) == []