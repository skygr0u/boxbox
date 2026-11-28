"""Tests for boxbox.analysis. The tables are small and made by hand."""

import pandas as pd
import pytest

from boxbox import analysis


def make_laps(drivers):
    """
    One row per lap. ``drivers`` maps a driver code to its list of times.

    Every lap is clean and the team is ``"Team " + the driver code``.
    """
    rows = [
        {"drv": drv, "team": f"Team {drv}", "time": time, "is_clean": True}
        for drv, times in drivers.items()
        for time in times
    ]
    return pd.DataFrame(rows)


def test_race_pace_uses_the_median_not_the_mean():
    # median 91.0, mean 92.0
    laps = make_laps({"AAA": [90.0, 91.0, 95.0]})

    pace = analysis.race_pace(laps)

    assert pace["median_lap_time"].tolist() == [91.0]


def test_race_pace_is_sorted_from_fastest_to_slowest():
    laps = make_laps({"SLO": [95.0] * 3, "FAS": [90.0] * 3, "MID": [92.0] * 3})

    pace = analysis.race_pace(laps)

    assert pace["drv"].tolist() == ["FAS", "MID", "SLO"]
    assert pace.index.tolist() == [0, 1, 2]


def test_race_pace_gap_is_measured_from_the_fastest():
    laps = make_laps({"SLO": [95.0] * 3, "FAS": [90.0] * 3, "MID": [92.0] * 3})

    pace = analysis.race_pace(laps)

    assert pace["gap"].tolist() == [0.0, 2.0, 5.0]


def test_race_pace_has_the_documented_columns():
    pace = analysis.race_pace(make_laps({"AAA": [90.0, 91.0]}))

    assert list(pace.columns) == [
        "drv",
        "team",
        "clean_laps",
        "median_lap_time",
        "gap",
    ]
    assert pace["team"].tolist() == ["Team AAA"]
    assert pace["clean_laps"].tolist() == [2]


def test_race_pace_ignores_laps_that_are_not_clean():
    laps = make_laps({"AAA": [90.0, 91.0, 92.0]})
    bad_lap = pd.DataFrame(
        [{"drv": "AAA", "team": "Team AAA", "time": 500.0, "is_clean": False}]
    )
    laps = pd.concat([laps, bad_lap], ignore_index=True)

    pace = analysis.race_pace(laps)

    assert pace["clean_laps"].tolist() == [3]
    assert pace["median_lap_time"].tolist() == [91.0]


def test_race_pace_leaves_out_a_driver_with_too_few_clean_laps():
    # The best driver has 10 clean laps, so the minimum is 7 (70 %).
    laps = make_laps({"AAA": [90.0] * 10, "BBB": [91.0] * 7, "CCC": [80.0] * 6})

    pace = analysis.race_pace(laps)

    # BBB has exactly 7 laps and stays; CCC has 6 and goes, even if fast.
    assert sorted(pace["drv"].tolist()) == ["AAA", "BBB"]


def test_race_pace_does_not_modify_its_input():
    laps = make_laps({"AAA": [90.0, 91.0], "BBB": [92.0, 93.0]})

    analysis.race_pace(laps)

    assert list(laps.columns) == ["drv", "team", "time", "is_clean"]
    assert len(laps) == 4


def test_race_pace_missing_column_raises():
    laps = make_laps({"AAA": [90.0]}).drop(columns=["is_clean"])

    with pytest.raises(KeyError):
        analysis.race_pace(laps)


# get_stints


def make_stint_laps(*stints):
    """
    One row per lap. Each stint is a tuple
    ``(drv, stint, compound, first_lap, number_of_laps, life_start)``.

    The age of the set (``life``) goes up by one on every lap of the stint.
    """
    rows = [
        {
            "drv": drv,
            "stint": stint,
            "compound": compound,
            "lap": first_lap + number,
            "life": life_start + number,
        }
        for drv, stint, compound, first_lap, laps, life_start in stints
        for number in range(laps)
    ]
    return pd.DataFrame(rows)


def test_get_stints_describes_a_stint():
    laps = make_stint_laps(("AAA", 1, "SOFT", 10, 5, 3))

    stints = analysis.get_stints(laps)

    assert stints.loc[0, "compound"] == "SOFT"
    assert stints.loc[0, "start_lap"] == 10
    assert stints.loc[0, "end_lap"] == 14
    assert stints.loc[0, "laps"] == 5
    assert stints.loc[0, "life_start"] == 3


def test_get_stints_has_the_documented_columns():
    stints = analysis.get_stints(make_stint_laps(("AAA", 1, "SOFT", 1, 3, 1)))

    assert list(stints.columns) == [
        "drv",
        "stint",
        "compound",
        "start_lap",
        "end_lap",
        "laps",
        "life_start",
    ]


def test_get_stints_gives_one_row_per_driver_and_stint():
    laps = make_stint_laps(
        ("AAA", 1, "SOFT", 1, 10, 1),
        ("AAA", 2, "HARD", 11, 10, 1),
        ("BBB", 1, "MEDIUM", 1, 15, 1),
    )

    stints = analysis.get_stints(laps)

    assert len(stints) == 3
    assert stints["laps"].tolist() == [10, 10, 15]


def test_get_stints_tells_a_used_set_from_a_new_one():
    laps = make_stint_laps(
        ("AAA", 1, "SOFT", 1, 5, 4),
        ("AAA", 2, "HARD", 6, 5, 1),
    )

    stints = analysis.get_stints(laps)

    assert stints["life_start"].tolist() == [4, 1]


def test_get_stints_is_sorted_by_driver_then_stint():
    laps = make_stint_laps(
        ("BBB", 2, "HARD", 11, 5, 1),
        ("BBB", 1, "SOFT", 1, 10, 1),
        ("AAA", 1, "MEDIUM", 1, 15, 1),
    )

    stints = analysis.get_stints(laps)

    assert stints["drv"].tolist() == ["AAA", "BBB", "BBB"]
    assert stints["stint"].tolist() == [1, 1, 2]
    assert stints.index.tolist() == [0, 1, 2]


def test_get_stints_labels_a_missing_compound_unknown():
    laps = make_stint_laps(("AAA", 1, "SOFT", 1, 3, 1), ("AAA", 2, None, 4, 3, 1))

    stints = analysis.get_stints(laps)

    assert stints["compound"].tolist() == ["SOFT", "UNKNOWN"]


def test_get_stints_keeps_the_compound_when_only_one_lap_is_missing():
    laps = make_stint_laps(("AAA", 1, "HARD", 1, 4, 1))
    laps.loc[1, "compound"] = None

    stints = analysis.get_stints(laps)

    assert stints["compound"].tolist() == ["HARD"]


def test_get_stints_uses_all_the_laps_not_only_the_clean_ones():
    laps = make_stint_laps(("AAA", 1, "SOFT", 1, 4, 1))
    laps["is_clean"] = [False, True, True, False]

    stints = analysis.get_stints(laps)

    assert stints["laps"].tolist() == [4]


def test_get_stints_does_not_modify_its_input():
    laps = make_stint_laps(("AAA", 1, "SOFT", 1, 3, 1))

    analysis.get_stints(laps)

    assert list(laps.columns) == ["drv", "stint", "compound", "lap", "life"]
    assert len(laps) == 3


def test_get_stints_missing_column_raises():
    laps = make_stint_laps(("AAA", 1, "SOFT", 1, 3, 1)).drop(columns=["life"])

    with pytest.raises(KeyError):
        analysis.get_stints(laps)


# driver_strategies


def make_driver_laps(drv, stints, positions, last_lap_completed=True):
    """
    The laps of one driver. ``stints`` is a list of ``(compound, laps)`` and
    ``positions`` has one position per lap.

    If ``last_lap_completed`` is False, the last lap has no time and no
    position, like the last lap of a driver who retired during it.
    """
    rows = []
    lap = 0
    for stint, (compound, count) in enumerate(stints, start=1):
        for age in range(count):
            lap += 1
            rows.append(
                {
                    "drv": drv,
                    "team": f"Team {drv}",
                    "stint": stint,
                    "compound": compound,
                    "lap": lap,
                    "life": 1 + age,
                    "time": 90.0,
                    "pos": float(positions[lap - 1]),
                }
            )
    laps = pd.DataFrame(rows)
    if not last_lap_completed:
        laps.loc[laps.index[-1], ["time", "pos"]] = float("nan")
    return laps


def make_race(*drivers):
    return pd.concat(drivers, ignore_index=True)


def test_driver_strategies_gives_the_strategy_and_the_stops():
    laps = make_driver_laps("AAA", [("SOFT", 5), ("HARD", 5), ("SOFT", 5)], [1] * 15)

    result = analysis.driver_strategies(laps)

    assert result["strategy"].tolist() == ["SOFT-HARD-SOFT"]
    assert result["stops"].tolist() == [2]
    assert result["team"].tolist() == ["Team AAA"]


def test_driver_strategies_has_the_documented_columns():
    laps = make_driver_laps("AAA", [("SOFT", 5)], [1] * 5)

    result = analysis.driver_strategies(laps)

    assert list(result.columns) == [
        "drv",
        "team",
        "strategy",
        "stops",
        "laps_completed",
        "classified",
        "pos_lap1",
        "final_pos",
        "positions_gained",
    ]


def test_driver_strategies_positions_gained_since_lap_1():
    race = make_race(
        make_driver_laps("AAA", [("SOFT", 10)], [5, 4, 3, 3, 3, 3, 3, 3, 3, 2]),
        make_driver_laps("BBB", [("SOFT", 10)], [1] * 10),
    )

    result = analysis.driver_strategies(race).set_index("drv")

    assert result.loc["AAA", "pos_lap1"] == 5
    assert result.loc["AAA", "final_pos"] == 2
    assert result.loc["AAA", "positions_gained"] == 3
    assert result.loc["BBB", "positions_gained"] == 0


def test_driver_strategies_more_laps_rank_ahead_of_a_better_last_position():
    # BBB was first when he retired after 6 laps; AAA finished fifth.
    race = make_race(
        make_driver_laps("AAA", [("SOFT", 10)], [5] * 10),
        make_driver_laps("BBB", [("SOFT", 6)], [1] * 6),
    )

    result = analysis.driver_strategies(race)

    assert result["drv"].tolist() == ["AAA", "BBB"]
    assert result["final_pos"].tolist() == [1, 2]


def test_driver_strategies_same_laps_are_ordered_by_last_position():
    race = make_race(
        make_driver_laps("AAA", [("SOFT", 10)], [2] * 10),
        make_driver_laps("BBB", [("SOFT", 10)], [1] * 10),
    )

    result = analysis.driver_strategies(race)

    assert result["drv"].tolist() == ["BBB", "AAA"]


def test_driver_strategies_a_last_lap_not_completed_gives_no_tie():
    # PER was third on lap 9 but did not complete lap 10, like HAM's rival at
    # the end of the real race: he must rank behind HAM, not tie with him.
    race = make_race(
        make_driver_laps("LEC", [("SOFT", 10)], [1] * 10),
        make_driver_laps("SAI", [("SOFT", 10)], [2] * 10),
        make_driver_laps("HAM", [("SOFT", 10)], [3] * 10),
        make_driver_laps("PER", [("SOFT", 10)], [3] * 10, last_lap_completed=False),
    )

    result = analysis.driver_strategies(race).set_index("drv")

    assert result.loc["PER", "laps_completed"] == 9
    assert result.loc["HAM", "final_pos"] == 3
    assert result.loc["PER", "final_pos"] == 4
    assert sorted(result["final_pos"].tolist()) == [1, 2, 3, 4]


def test_driver_strategies_classified_needs_90_percent_of_the_laps():
    race = make_race(
        make_driver_laps("AAA", [("SOFT", 10)], [1] * 10),
        make_driver_laps("BBB", [("SOFT", 9)], [2] * 9),
        make_driver_laps("CCC", [("SOFT", 8)], [3] * 8),
    )

    result = analysis.driver_strategies(race)

    assert len(result) == 3
    assert result["drv"].tolist() == ["AAA", "BBB", "CCC"]
    assert result["classified"].tolist() == [True, True, False]


def test_driver_strategies_does_not_modify_its_input():
    laps = make_driver_laps("AAA", [("SOFT", 5), ("HARD", 5)], [1] * 10)

    analysis.driver_strategies(laps)

    assert list(laps.columns) == [
        "drv",
        "team",
        "stint",
        "compound",
        "lap",
        "life",
        "time",
        "pos",
    ]
    assert len(laps) == 10


def test_driver_strategies_missing_column_raises():
    laps = make_driver_laps("AAA", [("SOFT", 5)], [1] * 5).drop(columns=["time"])

    with pytest.raises(KeyError):
        analysis.driver_strategies(laps)


# ---------------------------------------------------------------------------
# tyre_degradation
# ---------------------------------------------------------------------------


def make_degradation_laps(*stints):
    """
    One row per lap. Each stint is ``(drv, stint, compound, number_of_laps,
    slope)`` or the same with a sixth item, the positions of the laps that
    are not clean.

    ``life`` goes 1, 2, 3... and the lap time is ``90 + slope * (life - 1)``,
    so the true loss per lap of age is exactly ``slope``.
    """
    rows = []
    for drv, stint, compound, number_of_laps, slope, *rest in stints:
        not_clean = rest[0] if rest else ()
        for position in range(number_of_laps):
            rows.append(
                {
                    "drv": drv,
                    "stint": stint,
                    "compound": compound,
                    "life": position + 1,
                    "time": 90.0 + slope * position,
                    "is_clean": position not in not_clean,
                }
            )
    return pd.DataFrame(rows)


LONG = analysis.MIN_CLEAN_LAPS + 2


def test_tyre_degradation_measures_the_loss_per_lap_of_age():
    laps = make_degradation_laps(("AAA", 1, "SOFT", LONG, 0.1))
    result = analysis.tyre_degradation(laps)
    assert result["degradation_per_lap"].iloc[0] == pytest.approx(0.1)


def test_tyre_degradation_has_the_documented_columns():
    laps = make_degradation_laps(("AAA", 1, "SOFT", LONG, 0.1))
    result = analysis.tyre_degradation(laps)
    assert list(result.columns) == [
        "drv",
        "stint",
        "compound",
        "clean_laps",
        "degradation_per_lap",
    ]
    assert result["compound"].iloc[0] == "SOFT"
    assert result["clean_laps"].iloc[0] == LONG


def test_tyre_degradation_gives_one_row_per_driver_and_stint():
    laps = make_degradation_laps(
        ("BBB", 2, "HARD", LONG, 0.05),
        ("AAA", 1, "SOFT", LONG, 0.2),
        ("BBB", 1, "SOFT", LONG, 0.1),
    )
    result = analysis.tyre_degradation(laps)
    assert list(zip(result["drv"], result["stint"])) == [
        ("AAA", 1),
        ("BBB", 1),
        ("BBB", 2),
    ]
    assert list(result["degradation_per_lap"]) == pytest.approx([0.2, 0.1, 0.05])


def test_tyre_degradation_leaves_out_a_stint_with_too_few_clean_laps():
    laps = make_degradation_laps(
        ("AAA", 1, "SOFT", analysis.MIN_CLEAN_LAPS - 1, 0.1),
        ("BBB", 1, "SOFT", analysis.MIN_CLEAN_LAPS, 0.1),
    )
    result = analysis.tyre_degradation(laps)
    assert list(result["drv"]) == ["BBB"]


def test_tyre_degradation_ignores_laps_that_are_not_clean():
    # The last lap is not clean and very slow: it must change nothing.
    laps = make_degradation_laps(("AAA", 1, "SOFT", LONG, 0.1))
    laps.loc[laps["life"] == LONG, ["time", "is_clean"]] = [500.0, False]
    result = analysis.tyre_degradation(laps)
    assert result["clean_laps"].iloc[0] == LONG - 1
    assert result["degradation_per_lap"].iloc[0] == pytest.approx(0.1)


def test_tyre_degradation_divides_by_the_tyre_age_not_the_lap_count():
    # Five laps in the middle are not clean, so ``life`` has a gap there.
    laps = make_degradation_laps(
        ("AAA", 1, "SOFT", analysis.MIN_CLEAN_LAPS + 5, 0.1, range(3, 8))
    )
    result = analysis.tyre_degradation(laps)
    assert result["degradation_per_lap"].iloc[0] == pytest.approx(0.1)


def test_tyre_degradation_compares_only_the_first_and_last_laps():
    # Start 90 s, end 91 s, and a very slow middle that must not count.
    laps = make_degradation_laps(("AAA", 1, "SOFT", LONG, 0.0))
    first = analysis.FIRST_LAST_LAPS
    laps.loc[laps["life"] > LONG - first, "time"] = 91.0
    laps.loc[(laps["life"] > first) & (laps["life"] <= LONG - first), "time"] = 120.0
    result = analysis.tyre_degradation(laps)
    assert result["degradation_per_lap"].iloc[0] == pytest.approx(1.0 / (LONG - first))


def test_tyre_degradation_does_not_depend_on_the_row_order():
    # Curved times, so that taking the wrong laps would change the answer.
    laps = make_degradation_laps(("AAA", 1, "SOFT", LONG, 0.0))
    laps["time"] = 90.0 + 0.01 * laps["life"] ** 2
    shuffled = laps.sample(frac=1, random_state=0)
    expected = analysis.tyre_degradation(laps)
    result = analysis.tyre_degradation(shuffled)
    pd.testing.assert_frame_equal(result, expected)


def test_tyre_degradation_labels_a_missing_compound_unknown():
    laps = make_degradation_laps(("AAA", 1, None, LONG, 0.1))
    result = analysis.tyre_degradation(laps)
    assert result["compound"].iloc[0] == "UNKNOWN"


def test_tyre_degradation_gives_an_empty_table_with_columns_if_nothing_qualifies():
    laps = make_degradation_laps(("AAA", 1, "SOFT", analysis.MIN_CLEAN_LAPS - 1, 0.1))
    result = analysis.tyre_degradation(laps)
    assert result.empty
    assert list(result.columns) == [
        "drv",
        "stint",
        "compound",
        "clean_laps",
        "degradation_per_lap",
    ]


def test_tyre_degradation_does_not_modify_its_input():
    laps = make_degradation_laps(("AAA", 1, None, LONG, 0.1))
    before = laps.copy()
    analysis.tyre_degradation(laps)
    pd.testing.assert_frame_equal(laps, before)


def test_tyre_degradation_missing_column_raises():
    laps = make_degradation_laps(("AAA", 1, "SOFT", LONG, 0.1)).drop(columns="life")
    with pytest.raises(KeyError):
        analysis.tyre_degradation(laps)


def make_compound_table(soft, medium):
    return pd.DataFrame(
        {
            "compound": ["SOFT"] * len(soft) + ["MEDIUM"] * len(medium),
            "degradation_per_lap": soft + medium,
        }
    )


def test_compare_compounds_separated_groups_have_a_small_p_value():
    table = make_compound_table(
        [0.20, 0.22, 0.24, 0.26, 0.28, 0.30], [0.01, 0.03, 0.05, 0.07, 0.09, 0.11]
    )

    assert analysis.compare_compounds(table, "SOFT", "MEDIUM") < 0.05


def test_compare_compounds_equal_groups_have_a_large_p_value():
    values = [0.05, 0.10, 0.15, 0.20]
    table = make_compound_table(values, values)

    assert analysis.compare_compounds(table, "SOFT", "MEDIUM") > 0.9


def test_compare_compounds_unknown_compound_raises():
    table = make_compound_table([0.1, 0.2], [0.05, 0.07])

    with pytest.raises(ValueError, match="HARD"):
        analysis.compare_compounds(table, "SOFT", "HARD")
