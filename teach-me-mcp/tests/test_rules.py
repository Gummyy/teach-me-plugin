from teach_me import rules


def test_unevaluated_keeps_the_order_of_the_skills():
    assert rules.unevaluated(["select", "joins", "group-by"], [["joins"], []]) == ["select", "group-by"]


def test_long_runs_count_one_kind_and_reset_on_others():
    kinds = ["class", "class", "quiz", "class", "class", "resource", "class", "class", "deliverable", "class"]
    assert rules.long_runs(kinds, ("class",), ("quiz", "deliverable"), 3) == [(3, 7)]  # "resource" neither counts nor breaks
    assert rules.long_runs(kinds, ("class",), ("quiz", "deliverable"), 4) == []
    assert rules.long_runs(["class"] * 4, ("class",), ("quiz",), 3) == [(0, 3)]  # a run at the end of the plan


def test_missing():
    assert rules.missing(["deliverable", "quiz"], "deliverable", 2) == 1
    assert rules.missing(["deliverable"] * 3, "deliverable", 2) == 0
