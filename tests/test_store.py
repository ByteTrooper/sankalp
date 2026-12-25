from datetime import date, timedelta

from sankalp import store


def make_conn(tmp_path):
    return store.connect(str(tmp_path / "test.db"))


def test_add_and_summary(tmp_path):
    conn = make_conn(tmp_path)
    rid = store.add_resolution(conn, "Walk 5 km", "te-IN")
    store.add_checkin(conn, rid, "did it", True)
    store.add_checkin(conn, rid, "no", False)
    data = store.summary(conn, rid)
    assert data["checkins"] == 2
    assert data["kept"] == 1
    assert data["missed"] == 1
    assert data["last_answer"] == "no"


def test_streak_counts_consecutive_days_ending_today():
    today = date.today()
    days = [(today - timedelta(days=n)).isoformat() for n in range(3)]
    assert store.streak(days) == 3


def test_streak_survives_until_a_whole_day_is_missed():
    today = date.today()
    days = [(today - timedelta(days=n)).isoformat() for n in (1, 2)]
    assert store.streak(days) == 2


def test_streak_is_zero_when_the_last_day_is_old():
    old = (date.today() - timedelta(days=3)).isoformat()
    assert store.streak([old]) == 0


def test_streak_is_zero_without_checkins():
    assert store.streak([]) == 0
