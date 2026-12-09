import datetime as dt
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
from httpx import Response
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.models import Assignment

_STANDARD_SCALE = [
    {"letter": "A", "min_percent": "90"},
    {"letter": "B", "min_percent": "80"},
    {"letter": "C", "min_percent": "70"},
    {"letter": "D", "min_percent": "60"},
    {"letter": "F", "min_percent": "0"},
]


def _class(client: TestClient, name: str = "Room 5") -> str:
    r = client.post("/classes", json={"name": name})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _grade_level(client: TestClient, class_id: str, name: str, position: int = 0) -> str:
    r = client.post(f"/classes/{class_id}/grade-levels", json={"name": name, "position": position})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _scale(client: TestClient, class_id: str) -> None:
    r = client.put(f"/classes/{class_id}/grading-scale", json={"bands": _STANDARD_SCALE})
    assert r.status_code == 200, r.text


def _subject(client: TestClient, class_id: str, name: str = "Math") -> str:
    r = client.post(f"/classes/{class_id}/subjects", json={"name": name})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _category(client: TestClient, subject_id: str, name: str, weight: str) -> str:
    r = client.post(f"/subjects/{subject_id}/categories", json={"name": name, "weight": weight})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _assignment(
    client: TestClient,
    subject_id: str,
    category_id: str,
    name: str,
    max_points: str,
    audience: list[str],
) -> str:
    r = client.post(
        f"/subjects/{subject_id}/assignments",
        json={
            "name": name,
            "category_id": category_id,
            "max_points": max_points,
            "audience_grade_level_ids": audience,
        },
    )
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _student(
    client: TestClient, class_id: str, grade_level_id: str, first: str, last: str = "Test"
) -> str:
    r = client.post(
        f"/classes/{class_id}/students",
        json={"first_name": first, "last_name": last, "grade_level_id": grade_level_id},
    )
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _score(client: TestClient, student_id: str, assignment_id: str, points: str) -> Response:
    return client.put(
        f"/students/{student_id}/assignments/{assignment_id}/score",
        json={"points_earned": points},
    )


def _mixed_audience_setup(client: TestClient) -> dict[str, str]:
    """Combined 1st/2nd class, Math with HW 30% / Tests 70%; HW2 targets 2nd only."""
    class_id = _class(client, "Combined 1/2")
    first = _grade_level(client, class_id, "1st", 1)
    second = _grade_level(client, class_id, "2nd", 2)
    _scale(client, class_id)
    subject = _subject(client, class_id, "Math")
    homework = _category(client, subject, "Homework", "30")
    tests = _category(client, subject, "Tests", "70")
    hw1 = _assignment(client, subject, homework, "HW1", "10", [])
    hw2 = _assignment(client, subject, homework, "HW2", "10", [second])
    test1 = _assignment(client, subject, tests, "Test1", "100", [])
    alice = _student(client, class_id, first, "Alice")  # 1st grade
    bob = _student(client, class_id, second, "Bob")  # 2nd grade
    return {
        "class_id": class_id,
        "first": first,
        "second": second,
        "subject": subject,
        "homework": homework,
        "tests": tests,
        "hw1": hw1,
        "hw2": hw2,
        "test1": test1,
        "alice": alice,
        "bob": bob,
    }


def test_class_crud(client: TestClient) -> None:
    class_id = _class(client, "Room 5")
    assert client.get(f"/classes/{class_id}").json()["name"] == "Room 5"
    assert client.patch(f"/classes/{class_id}", json={"name": "Room 6"}).json()["name"] == "Room 6"
    assert any(c["id"] == class_id for c in client.get("/classes").json())
    assert client.delete(f"/classes/{class_id}").status_code == 204
    assert client.get(f"/classes/{class_id}").status_code == 404


def test_class_counts(client: TestClient) -> None:
    s = _mixed_audience_setup(client)
    quizzes = _category(client, s["subject"], "Quizzes", "0")  # no assignments: a zero entry
    carol = _student(client, s["class_id"], s["first"], "Carol")  # no scores: a zero entry
    test2 = _assignment(client, s["subject"], s["tests"], "Test2", "100", [])  # no scores
    _score(client, s["alice"], s["hw1"], "8")
    _score(client, s["alice"], s["test1"], "90")
    _score(client, s["bob"], s["hw1"], "8")
    _score(client, s["bob"], s["hw2"], "10")
    _score(client, s["bob"], s["test1"], "90")

    r = client.get(f"/classes/{s['class_id']}/counts")
    assert r.status_code == 200
    assert r.json() == {
        "totals": {"students": 3, "subjects": 1, "categories": 3, "assignments": 4, "scores": 5},
        "students": {s["alice"]: {"scores": 2}, s["bob"]: {"scores": 3}, carol: {"scores": 0}},
        "subjects": {s["subject"]: {"categories": 3, "assignments": 4, "scores": 5}},
        "categories": {
            s["homework"]: {"assignments": 2, "scores": 3},
            s["tests"]: {"assignments": 2, "scores": 2},
            quizzes: {"assignments": 0, "scores": 0},
        },
        "assignments": {
            s["hw1"]: {"scores": 2},
            s["hw2"]: {"scores": 1},
            s["test1"]: {"scores": 2},
            test2: {"scores": 0},
        },
    }


def test_class_counts_for_an_empty_class_are_zero(client: TestClient) -> None:
    class_id = _class(client)
    r = client.get(f"/classes/{class_id}/counts")
    assert r.status_code == 200
    assert r.json() == {
        "totals": {"students": 0, "subjects": 0, "categories": 0, "assignments": 0, "scores": 0},
        "students": {},
        "subjects": {},
        "categories": {},
        "assignments": {},
    }


def test_class_counts_for_an_unknown_class_is_404(client: TestClient) -> None:
    assert client.get(f"/classes/{uuid4()}/counts").status_code == 404


def test_assignments_list_in_creation_order(client: TestClient, db_session: Session) -> None:
    class_id = _class(client)
    subject = _subject(client, class_id)
    category = _category(client, subject, "Tests", "100")
    ids = [_assignment(client, subject, category, name, "10", []) for name in ("C", "A", "B")]
    # One test transaction means now() is the same for every row; set distinct timestamps.
    start = dt.datetime(2026, 9, 1, tzinfo=dt.UTC)
    for minutes, id_ in enumerate(ids):
        db_session.execute(
            update(Assignment)
            .where(Assignment.id == UUID(id_))
            .values(created_at=start + dt.timedelta(minutes=minutes))
        )
    db_session.flush()

    names = [a["name"] for a in client.get(f"/subjects/{subject}/assignments").json()]
    assert names == ["C", "A", "B"]


def test_duplicate_grade_level_conflicts(client: TestClient) -> None:
    class_id = _class(client)
    _grade_level(client, class_id, "1st")
    dup = client.post(f"/classes/{class_id}/grade-levels", json={"name": "1st", "position": 2})
    assert dup.status_code == 409


def test_student_grade_level_must_belong_to_class(client: TestClient) -> None:
    other = _class(client, "Other")
    foreign_gl = _grade_level(client, other, "1st")
    class_id = _class(client, "Mine")
    r = client.post(
        f"/classes/{class_id}/students", json={"first_name": "X", "grade_level_id": foreign_gl}
    )
    assert r.status_code == 422


def test_students_list_by_last_then_first_name_ignoring_case(client: TestClient) -> None:
    class_id = _class(client)
    grade_level = _grade_level(client, class_id, "1st")
    _scale(client, class_id)
    subject = _subject(client, class_id)
    _category(client, subject, "HW", "100")
    zed = _student(client, class_id, grade_level, "Zed", "Adams")
    amy = _student(client, class_id, grade_level, "amy", "Baker")
    bob = _student(client, class_id, grade_level, "Bob", "Baker")
    expected = [zed, amy, bob]

    listed = client.get(f"/classes/{class_id}/students").json()
    assert [st["id"] for st in listed] == expected
    grades = client.get(f"/classes/{class_id}/subjects/{subject}/grades").json()["grades"]
    assert [g["student_id"] for g in grades] == expected


def test_create_student_without_last_name_defaults_to_empty(client: TestClient) -> None:
    class_id = _class(client)
    grade_level = _grade_level(client, class_id, "1st")
    r = client.post(
        f"/classes/{class_id}/students",
        json={"first_name": " Cher ", "grade_level_id": grade_level},
    )
    assert r.status_code == 201, r.text
    assert (r.json()["first_name"], r.json()["last_name"]) == ("Cher", "")


def test_create_student_with_blank_first_name_is_rejected(client: TestClient) -> None:
    class_id = _class(client)
    grade_level = _grade_level(client, class_id, "1st")
    for first in ("", "   "):
        r = client.post(
            f"/classes/{class_id}/students",
            json={"first_name": first, "grade_level_id": grade_level},
        )
        assert r.status_code == 422, first


def test_patch_student_name_fields(client: TestClient) -> None:
    class_id = _class(client)
    grade_level = _grade_level(client, class_id, "1st")
    student = _student(client, class_id, grade_level, "Ann", "Lee")

    cleared = client.patch(f"/students/{student}", json={"last_name": ""})
    assert cleared.status_code == 200, cleared.text
    assert (cleared.json()["first_name"], cleared.json()["last_name"]) == ("Ann", "")

    blank = client.patch(f"/students/{student}", json={"first_name": "   "})
    assert blank.status_code == 422


def test_assignment_audience_must_belong_to_class(client: TestClient) -> None:
    other = _class(client, "Other")
    foreign_gl = _grade_level(client, other, "1st")
    class_id = _class(client, "Mine")
    subject = _subject(client, class_id)
    category = _category(client, subject, "HW", "100")
    r = client.post(
        f"/subjects/{subject}/assignments",
        json={
            "name": "X",
            "category_id": category,
            "max_points": "10",
            "audience_grade_level_ids": [foreign_gl],
        },
    )
    assert r.status_code == 422


def test_scoring_outside_audience_is_rejected(client: TestClient) -> None:
    s = _mixed_audience_setup(client)
    # Alice is 1st grade; HW2 targets 2nd grade only.
    r = _score(client, s["alice"], s["hw2"], "5")
    assert r.status_code == 422


def test_grade_is_numeric_and_respects_audience(client: TestClient) -> None:
    s = _mixed_audience_setup(client)
    assert _score(client, s["alice"], s["hw1"], "8").status_code == 200
    assert _score(client, s["alice"], s["test1"], "90").status_code == 200

    alice_grade = client.get(f"/students/{s['alice']}/subjects/{s['subject']}/grade").json()
    assert alice_grade["is_incomplete"] is False
    assert alice_grade["percent"] == "87.00"  # 80*0.3 + 90*0.7, HW2 out of audience
    assert alice_grade["letter"] == "B"

    _score(client, s["bob"], s["hw1"], "8")
    _score(client, s["bob"], s["hw2"], "10")
    _score(client, s["bob"], s["test1"], "90")
    bob_grade = client.get(f"/students/{s['bob']}/subjects/{s['subject']}/grade").json()
    assert bob_grade["percent"] == "90.00"  # HW2 applies for a 2nd grader
    assert bob_grade["letter"] == "A"


def test_grade_incomplete_when_category_empty(client: TestClient) -> None:
    s = _mixed_audience_setup(client)
    _score(client, s["alice"], s["hw1"], "8")  # Tests left blank
    grade = client.get(f"/students/{s['alice']}/subjects/{s['subject']}/grade").json()
    assert grade["is_incomplete"] is True
    assert grade["percent"] is None and grade["letter"] is None
    assert "empty_category" in {r["code"] for r in grade["incomplete_reasons"]}


def test_grade_incomplete_when_weights_not_100(client: TestClient) -> None:
    class_id = _class(client)
    grade_level = _grade_level(client, class_id, "1st")
    _scale(client, class_id)
    subject = _subject(client, class_id)
    c1 = _category(client, subject, "A", "30")
    c2 = _category(client, subject, "B", "30")  # totals 60%, not 100%
    a1 = _assignment(client, subject, c1, "A1", "10", [])
    a2 = _assignment(client, subject, c2, "B1", "10", [])
    student = _student(client, class_id, grade_level, "Z")
    _score(client, student, a1, "10")
    _score(client, student, a2, "10")

    grade = client.get(f"/students/{student}/subjects/{subject}/grade").json()
    assert grade["is_incomplete"] is True
    assert grade["percent"] is None
    assert grade["letter"] is None
    assert "weights_not_100" in {r["code"] for r in grade["incomplete_reasons"]}


def _single_category_setup(client: TestClient) -> dict[str, str]:
    """One Category (weight 100) with two 10-point Assignments and one Student."""
    class_id = _class(client)
    grade_level = _grade_level(client, class_id, "1st")
    _scale(client, class_id)
    subject = _subject(client, class_id)
    category = _category(client, subject, "HW", "100")
    return {
        "subject": subject,
        "a1": _assignment(client, subject, category, "A1", "10", []),
        "a2": _assignment(client, subject, category, "A2", "10", []),
        "student": _student(client, class_id, grade_level, "Z"),
    }


def _grade(client: TestClient, student_id: str, subject_id: str) -> dict[str, Any]:
    return client.get(f"/students/{student_id}/subjects/{subject_id}/grade").json()


def test_blank_assignment_is_excluded_from_category_percent(client: TestClient) -> None:
    s = _single_category_setup(client)
    _score(client, s["student"], s["a1"], "10")  # a2 left blank

    grade = _grade(client, s["student"], s["subject"])
    assert Decimal(grade["categories"][0]["percent"]) == 100
    assert grade["categories"][0]["scored_count"] == 1
    assert grade["is_incomplete"] is False
    assert grade["percent"] == "100.00"
    assert grade["letter"] == "A"


def test_explicit_zero_score_counts_against_the_grade(client: TestClient) -> None:
    s = _single_category_setup(client)
    _score(client, s["student"], s["a1"], "10")
    assert _score(client, s["student"], s["a2"], "0").status_code == 200

    grade = _grade(client, s["student"], s["subject"])
    assert Decimal(grade["categories"][0]["percent"]) == 50
    assert grade["percent"] == "50.00"
    assert grade["letter"] == "F"


def test_deleting_a_score_makes_it_blank_again(client: TestClient) -> None:
    s = _single_category_setup(client)
    _score(client, s["student"], s["a1"], "10")
    _score(client, s["student"], s["a2"], "0")
    assert _grade(client, s["student"], s["subject"])["percent"] == "50.00"

    r = client.delete(f"/students/{s['student']}/assignments/{s['a2']}/score")
    assert r.status_code == 204

    grade = _grade(client, s["student"], s["subject"])
    assert Decimal(grade["categories"][0]["percent"]) == 100
    assert grade["categories"][0]["scored_count"] == 1
    assert grade["percent"] == "100.00"


def test_deleting_a_missing_score_is_404(client: TestClient) -> None:
    s = _single_category_setup(client)
    r = client.delete(f"/students/{s['student']}/assignments/{s['a1']}/score")
    assert r.status_code == 404


def test_saving_category_weights_over_100_is_accepted(client: TestClient) -> None:
    subject = _subject(client, _class(client))
    _category(client, subject, "A", "60")  # each helper call asserts 201
    _category(client, subject, "B", "60")


def test_patching_a_weight_so_total_is_not_100_is_accepted(client: TestClient) -> None:
    subject = _subject(client, _class(client))
    _category(client, subject, "A", "50")
    other = _category(client, subject, "B", "50")

    r = client.patch(f"/categories/{other}", json={"weight": "30"})
    assert r.status_code == 200
    assert r.json()["weight"] == "30.00"


def test_weights_over_100_make_grade_incomplete_with_weights_not_100(client: TestClient) -> None:
    class_id = _class(client)
    grade_level = _grade_level(client, class_id, "1st")
    _scale(client, class_id)
    subject = _subject(client, class_id)
    c1 = _category(client, subject, "A", "60")
    c2 = _category(client, subject, "B", "60")
    student = _student(client, class_id, grade_level, "Z")
    _score(client, student, _assignment(client, subject, c1, "A1", "10", []), "10")
    _score(client, student, _assignment(client, subject, c2, "B1", "10", []), "10")

    grade = _grade(client, student, subject)
    assert grade["is_incomplete"] is True
    assert grade["percent"] is None
    assert grade["letter"] is None
    assert [r["code"] for r in grade["incomplete_reasons"]] == ["weights_not_100"]


def test_empty_category_and_bad_weights_give_both_reasons_empty_category_first(
    client: TestClient,
) -> None:
    class_id = _class(client)
    grade_level = _grade_level(client, class_id, "1st")
    _scale(client, class_id)
    subject = _subject(client, class_id)
    c1 = _category(client, subject, "A", "30")
    _category(client, subject, "B", "30")  # empty; total 60%
    student = _student(client, class_id, grade_level, "Z")
    _score(client, student, _assignment(client, subject, c1, "A1", "10", []), "10")

    grade = _grade(client, student, subject)
    assert [r["code"] for r in grade["incomplete_reasons"]] == [
        "empty_category",
        "weights_not_100",
    ]


def test_all_weights_zero_gives_weights_not_100(client: TestClient) -> None:
    class_id = _class(client)
    grade_level = _grade_level(client, class_id, "1st")
    _scale(client, class_id)
    subject = _subject(client, class_id)
    category = _category(client, subject, "A", "0")
    student = _student(client, class_id, grade_level, "Z")
    _score(client, student, _assignment(client, subject, category, "A1", "10", []), "10")

    grade = _grade(client, student, subject)
    assert grade["is_incomplete"] is True
    assert grade["percent"] is None
    assert [r["code"] for r in grade["incomplete_reasons"]] == ["weights_not_100"]


def test_roster_grades(client: TestClient) -> None:
    s = _mixed_audience_setup(client)
    _score(client, s["alice"], s["hw1"], "8")
    _score(client, s["alice"], s["test1"], "90")
    _score(client, s["bob"], s["hw1"], "8")
    _score(client, s["bob"], s["hw2"], "10")
    _score(client, s["bob"], s["test1"], "90")

    r = client.get(f"/classes/{s['class_id']}/subjects/{s['subject']}/grades")
    assert r.status_code == 200
    body = r.json()
    assert body["subject_id"] == s["subject"]
    by_student = {g["student_id"]: g for g in body["grades"]}
    assert by_student[s["alice"]]["letter"] == "B"
    assert by_student[s["bob"]]["letter"] == "A"


def test_delete_grade_level_with_students_is_blocked(client: TestClient) -> None:
    s = _mixed_audience_setup(client)
    # 'first' holds Alice — deleting it must not silently cascade her away.
    assert client.delete(f"/grade-levels/{s['first']}").status_code == 409
    # A Grade Level with no Students deletes cleanly.
    empty = _grade_level(client, s["class_id"], "3rd", 3)
    assert client.delete(f"/grade-levels/{empty}").status_code == 204


def test_list_under_missing_parent_is_404(client: TestClient) -> None:
    missing = uuid4()
    assert client.get(f"/classes/{missing}/subjects").status_code == 404
    assert client.get(f"/classes/{missing}/students").status_code == 404
    assert client.get(f"/subjects/{missing}/assignments").status_code == 404


def test_assignment_category_must_belong_to_subject(client: TestClient) -> None:
    class_id = _class(client)
    subject_a = _subject(client, class_id, "A")
    subject_b = _subject(client, class_id, "B")
    foreign_category = _category(client, subject_a, "HW", "100")
    r = client.post(
        f"/subjects/{subject_b}/assignments",
        json={
            "name": "X",
            "category_id": foreign_category,
            "max_points": "10",
            "audience_grade_level_ids": [],
        },
    )
    assert r.status_code == 422


def test_grading_scale_bands_sorted_high_to_low(client: TestClient) -> None:
    class_id = _class(client)
    _scale(client, class_id)
    bands = client.get(f"/classes/{class_id}/grading-scale").json()["bands"]
    mins = [float(b["min_percent"]) for b in bands]
    assert mins == sorted(mins, reverse=True)
    assert bands[0]["letter"] == "A"


def test_list_subject_scores_returns_all_scores_for_the_subject(client: TestClient) -> None:
    s = _mixed_audience_setup(client)
    _score(client, s["alice"], s["hw1"], "8")
    _score(client, s["bob"], s["hw1"], "7")
    _score(client, s["bob"], s["hw2"], "10")

    r = client.get(f"/classes/{s['class_id']}/subjects/{s['subject']}/scores")
    assert r.status_code == 200
    scores = r.json()
    pairs = {(x["student_id"], x["assignment_id"]): x["points_earned"] for x in scores}
    assert len(pairs) == 3
    assert pairs[(s["alice"], s["hw1"])] == "8.00"
    assert pairs[(s["bob"], s["hw2"])] == "10.00"


def test_list_subject_scores_rejects_subject_outside_class(client: TestClient) -> None:
    s = _mixed_audience_setup(client)
    other_class = _class(client, "Other")
    r = client.get(f"/classes/{other_class}/subjects/{s['subject']}/scores")
    assert r.status_code == 422


# --- #22 hardening (R-03, R-04, R-05, R-13, R-14) ---------------------------


def test_saving_the_grading_scale_twice_returns_the_new_cutoffs(client: TestClient) -> None:
    class_id = _class(client)
    _scale(client, class_id)
    changed = [
        {**band, "min_percent": "85"} if band["letter"] == "B" else band for band in _STANDARD_SCALE
    ]

    r = client.put(f"/classes/{class_id}/grading-scale", json={"bands": changed})

    assert r.status_code == 200, r.text
    cutoffs = {band["letter"]: band["min_percent"] for band in r.json()["bands"]}
    assert cutoffs["B"] == "85.00"
    assert cutoffs["A"] == "90.00"


def test_grading_scale_without_a_band_at_zero_is_rejected(client: TestClient) -> None:
    class_id = _class(client)
    bands = [{"letter": "A", "min_percent": "90"}, {"letter": "D", "min_percent": "60"}]

    r = client.put(f"/classes/{class_id}/grading-scale", json={"bands": bands})

    assert r.status_code == 422
    assert r.json()["detail"] == "The grading scale needs a band that starts at 0%."


def test_score_of_ten_thousand_is_rejected_not_500(client: TestClient) -> None:
    s = _mixed_audience_setup(client)
    assert _score(client, s["alice"], s["hw1"], "10000").status_code == 422


def test_score_with_three_decimals_is_rejected(client: TestClient) -> None:
    s = _mixed_audience_setup(client)
    assert _score(client, s["alice"], s["hw1"], "8.555").status_code == 422


def test_score_of_zero_is_still_accepted(client: TestClient) -> None:
    s = _mixed_audience_setup(client)
    assert _score(client, s["alice"], s["hw1"], "0").status_code == 200


def test_category_weight_with_three_decimals_is_rejected(client: TestClient) -> None:
    subject = _subject(client, _class(client))
    r = client.post(f"/subjects/{subject}/categories", json={"name": "HW", "weight": "33.333"})
    assert r.status_code == 422


def test_name_with_a_nul_character_is_rejected(client: TestClient) -> None:
    r = client.post("/classes", json={"name": "Room\x005"})
    assert r.status_code == 422


def test_grade_level_position_out_of_range_is_rejected(client: TestClient) -> None:
    class_id = _class(client)
    r = client.post(f"/classes/{class_id}/grade-levels", json={"name": "1st", "position": 2**31})
    assert r.status_code == 422


def test_delete_grade_level_in_an_assignment_audience_is_blocked(client: TestClient) -> None:
    s = _mixed_audience_setup(client)
    empty = _grade_level(client, s["class_id"], "3rd", 3)
    r = client.post(
        f"/subjects/{s['subject']}/assignments",
        json={
            "name": "HW3",
            "category_id": s["homework"],
            "max_points": "10",
            "audience_grade_level_ids": [empty],
        },
    )
    assert r.status_code == 201, r.text
    assignment_id = r.json()["id"]

    blocked = client.delete(f"/grade-levels/{empty}")

    assert blocked.status_code == 409
    assert blocked.json()["detail"] == "Remove this grade level from assignment audiences first."
    audience = client.get(f"/assignments/{assignment_id}").json()["audience_grade_level_ids"]
    assert audience == [empty]


def test_patch_class_name_null_is_422(client: TestClient) -> None:
    class_id = _class(client)
    r = client.patch(f"/classes/{class_id}", json={"name": None})
    assert r.status_code == 422
    assert r.json()["detail"] == "name cannot be null"


def test_patch_assignment_category_null_is_422(client: TestClient) -> None:
    s = _mixed_audience_setup(client)
    r = client.patch(f"/assignments/{s['hw2']}", json={"category_id": None})
    assert r.status_code == 422


def test_patch_assignment_audience_null_clears_the_audience(client: TestClient) -> None:
    s = _mixed_audience_setup(client)
    r = client.patch(f"/assignments/{s['hw2']}", json={"audience_grade_level_ids": None})
    assert r.status_code == 200, r.text
    assert r.json()["audience_grade_level_ids"] == []


def test_category_with_no_assignment_for_the_grade_level_says_so(client: TestClient) -> None:
    """R-15: Homework has only a 2nd-grade Assignment, so the 1st grader is Incomplete
    and the message says no Assignment applies (scoring cannot fix it)."""
    class_id = _class(client, "Combined 1/2")
    first = _grade_level(client, class_id, "1st", 1)
    second = _grade_level(client, class_id, "2nd", 2)
    _scale(client, class_id)
    subject = _subject(client, class_id)
    homework = _category(client, subject, "Homework", "30")
    tests = _category(client, subject, "Tests", "70")
    _assignment(client, subject, homework, "HW2", "10", [second])
    test1 = _assignment(client, subject, tests, "Test1", "100", [])
    alice = _student(client, class_id, first, "Alice")
    bob = _student(client, class_id, second, "Bob")
    _score(client, alice, test1, "90")
    _score(client, bob, test1, "90")

    alice_reasons = _grade(client, alice, subject)["incomplete_reasons"]
    assert alice_reasons == [
        {
            "code": "empty_category",
            "category_id": homework,
            "message": "Homework has no assignments for this grade level yet.",
        }
    ]
    bob_reasons = _grade(client, bob, subject)["incomplete_reasons"]
    assert bob_reasons == [
        {
            "code": "empty_category",
            "category_id": homework,
            "message": "Homework has no scored assignments yet.",
        }
    ]


def test_category_percent_is_rounded_to_two_decimals(client: TestClient) -> None:
    """R-08: 1 of 3 points is shown as 33.33, not 28 digits."""
    class_id = _class(client)
    grade_level = _grade_level(client, class_id, "1st")
    _scale(client, class_id)
    subject = _subject(client, class_id)
    category = _category(client, subject, "HW", "100")
    assignment = _assignment(client, subject, category, "A1", "3", [])
    student = _student(client, class_id, grade_level, "Z")
    _score(client, student, assignment, "1")

    grade = _grade(client, student, subject)
    assert grade["categories"][0]["percent"] == "33.33"
    assert grade["percent"] == "33.33"


# --- Subject Grade Levels ----------------------------------------------------


def _sgl(subject_id: str, grade_level_id: str) -> dict[str, str]:
    return {"subject_id": subject_id, "grade_level_id": grade_level_id}


def _patch_sgl(client: TestClient, student_id: str, rows: list[dict[str, str]]) -> Response:
    return client.patch(f"/students/{student_id}", json={"subject_grade_levels": rows})


def test_student_starts_with_no_subject_grade_levels(client: TestClient) -> None:
    s = _mixed_audience_setup(client)
    assert client.get(f"/students/{s['alice']}").json()["subject_grade_levels"] == []


def test_create_student_with_subject_grade_level(client: TestClient) -> None:
    s = _mixed_audience_setup(client)
    rows = [_sgl(s["subject"], s["second"])]
    r = client.post(
        f"/classes/{s['class_id']}/students",
        json={
            "first_name": "Cy",
            "grade_level_id": s["first"],
            "subject_grade_levels": rows,
        },
    )
    assert r.status_code == 201, r.text
    assert r.json()["subject_grade_levels"] == rows


def test_patch_replaces_subject_grade_levels(client: TestClient) -> None:
    s = _mixed_audience_setup(client)
    rows = [_sgl(s["subject"], s["second"])]
    assert _patch_sgl(client, s["alice"], rows).json()["subject_grade_levels"] == rows
    assert _patch_sgl(client, s["alice"], []).json()["subject_grade_levels"] == []
    assert _patch_sgl(client, s["alice"], rows).json()["subject_grade_levels"] == rows


def test_patch_changes_stored_subject_grade_level_directly(client: TestClient) -> None:
    s = _mixed_audience_setup(client)
    third = _grade_level(client, s["class_id"], "3rd", 3)
    assert _patch_sgl(client, s["alice"], [_sgl(s["subject"], s["second"])]).status_code == 200
    rows = [_sgl(s["subject"], third)]
    r = _patch_sgl(client, s["alice"], rows)
    assert r.status_code == 200, r.text
    assert r.json()["subject_grade_levels"] == rows
    r = _patch_sgl(client, s["alice"], rows)
    assert r.status_code == 200, r.text
    assert r.json()["subject_grade_levels"] == rows


def test_unknown_ids_are_422(client: TestClient) -> None:
    s = _mixed_audience_setup(client)
    assert _patch_sgl(client, s["alice"], [_sgl(str(uuid4()), s["second"])]).status_code == 422
    assert _patch_sgl(client, s["alice"], [_sgl(s["subject"], str(uuid4()))]).status_code == 422


def test_deleting_student_or_class_with_subject_grade_levels(client: TestClient) -> None:
    s = _mixed_audience_setup(client)
    _patch_sgl(client, s["alice"], [_sgl(s["subject"], s["second"])])
    assert client.delete(f"/students/{s['alice']}").status_code == 204
    s = _mixed_audience_setup(client)
    _patch_sgl(client, s["alice"], [_sgl(s["subject"], s["second"])])
    assert client.delete(f"/classes/{s['class_id']}").status_code == 204


def test_subject_grade_level_equal_to_grade_level_is_dropped(client: TestClient) -> None:
    s = _mixed_audience_setup(client)
    r = _patch_sgl(client, s["alice"], [_sgl(s["subject"], s["first"])])
    assert r.status_code == 200
    assert r.json()["subject_grade_levels"] == []


def test_changing_grade_level_drops_now_equal_rows(client: TestClient) -> None:
    s = _mixed_audience_setup(client)
    _patch_sgl(client, s["alice"], [_sgl(s["subject"], s["second"])])
    r = client.patch(f"/students/{s['alice']}", json={"grade_level_id": s["second"]})
    assert r.status_code == 200
    assert r.json()["subject_grade_levels"] == []
    rows = [_sgl(s["subject"], s["second"])]
    _patch_sgl(client, s["bob"], [_sgl(s["subject"], s["first"])])
    r = client.patch(
        f"/students/{s['bob']}",
        json={"grade_level_id": s["first"], "subject_grade_levels": rows},
    )
    assert r.status_code == 200
    assert r.json()["subject_grade_levels"] == rows


def test_null_subject_grade_levels_is_422(client: TestClient) -> None:
    s = _mixed_audience_setup(client)
    r = client.patch(f"/students/{s['alice']}", json={"subject_grade_levels": None})
    assert r.status_code == 422


def test_subject_grade_level_from_other_class_is_422(client: TestClient) -> None:
    s = _mixed_audience_setup(client)
    other = _class(client, "Other")
    other_gl = _grade_level(client, other, "K", 0)
    other_subject = _subject(client, other, "Art")
    assert _patch_sgl(client, s["alice"], [_sgl(other_subject, s["second"])]).status_code == 422
    assert _patch_sgl(client, s["alice"], [_sgl(s["subject"], other_gl)]).status_code == 422


def test_duplicate_subject_is_422(client: TestClient) -> None:
    s = _mixed_audience_setup(client)
    third = _grade_level(client, s["class_id"], "3rd", 3)
    rows = [_sgl(s["subject"], s["second"]), _sgl(s["subject"], third)]
    assert _patch_sgl(client, s["alice"], rows).status_code == 422


def test_deleting_subject_removes_subject_grade_levels(client: TestClient) -> None:
    s = _mixed_audience_setup(client)
    _patch_sgl(client, s["alice"], [_sgl(s["subject"], s["second"])])
    assert client.delete(f"/subjects/{s['subject']}").status_code == 204
    assert client.get(f"/students/{s['alice']}").json()["subject_grade_levels"] == []


def test_deleting_referenced_grade_level_is_409(client: TestClient) -> None:
    s = _mixed_audience_setup(client)
    third = _grade_level(client, s["class_id"], "3rd", 3)
    _patch_sgl(client, s["alice"], [_sgl(s["subject"], third)])
    r = client.delete(f"/grade-levels/{third}")
    assert r.status_code == 409
    assert "subject" in r.json()["detail"]


def _sgl_setup(client: TestClient) -> dict[str, str]:
    """Mixed setup plus 1st-only Math and 2nd-only Writing Assignments; Alice Math->2nd."""
    s = _mixed_audience_setup(client)
    s["hw_first"] = _assignment(client, s["subject"], s["homework"], "HW1st", "10", [s["first"]])
    writing = _subject(client, s["class_id"], "Writing")
    essays = _category(client, writing, "Essays", "100")
    s["writing"] = writing
    s["essay"] = _assignment(client, writing, essays, "Essay", "10", [s["second"]])
    _patch_sgl(client, s["alice"], [_sgl(s["subject"], s["second"])])
    return s


def test_subject_grade_level_allows_scoring_other_level_in_that_subject(
    client: TestClient,
) -> None:
    s = _sgl_setup(client)
    assert _score(client, s["alice"], s["hw2"], "8").status_code == 200


def test_subject_grade_level_does_not_apply_to_other_subjects(client: TestClient) -> None:
    s = _sgl_setup(client)
    assert _score(client, s["alice"], s["essay"], "8").status_code == 422


def test_subject_grade_level_excludes_home_level_only_assignments(client: TestClient) -> None:
    s = _sgl_setup(client)
    assert _score(client, s["alice"], s["hw_first"], "8").status_code == 422


def _homework_percent(grade: dict[str, Any], category_id: str) -> Decimal:
    (cat,) = [c for c in grade["categories"] if c["category_id"] == category_id]
    return Decimal(cat["percent"])


def test_grade_uses_subject_grade_level(client: TestClient) -> None:
    s = _sgl_setup(client)
    _score(client, s["alice"], s["hw1"], "10")
    _score(client, s["alice"], s["hw2"], "5")

    grade = _grade(client, s["alice"], s["subject"])
    assert _homework_percent(grade, s["homework"]) == 75  # HW1 + HW2; HW1st excluded
    roster = client.get(f"/classes/{s['class_id']}/subjects/{s['subject']}/grades").json()
    by_student = {g["student_id"]: g for g in roster["grades"]}
    assert by_student[s["alice"]] == grade


def test_subject_grade_level_leaves_other_subject_grade_unchanged(client: TestClient) -> None:
    s = _mixed_audience_setup(client)
    writing = _subject(client, s["class_id"], "Writing")
    essays = _category(client, writing, "Essays", "100")
    essay = _assignment(client, writing, essays, "Essay", "10", [])
    _score(client, s["alice"], essay, "8")
    before = _grade(client, s["alice"], writing)

    _patch_sgl(client, s["alice"], [_sgl(s["subject"], s["second"])])

    assert _grade(client, s["alice"], writing) == before


def test_switching_subject_grade_level_back_restores_grade(client: TestClient) -> None:
    s = _mixed_audience_setup(client)
    _score(client, s["alice"], s["hw1"], "10")
    original = _grade(client, s["alice"], s["subject"])

    _patch_sgl(client, s["alice"], [_sgl(s["subject"], s["second"])])
    assert _score(client, s["alice"], s["hw2"], "5").status_code == 200
    _patch_sgl(client, s["alice"], [])

    assert _grade(client, s["alice"], s["subject"]) == original
    scores = client.get(f"/classes/{s['class_id']}/subjects/{s['subject']}/scores").json()
    assert (s["alice"], s["hw2"]) in {(x["student_id"], x["assignment_id"]) for x in scores}
