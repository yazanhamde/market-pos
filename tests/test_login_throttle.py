import pytest

from database import data_access as d, throttle
from ui.login_screen import LoginScreen


@pytest.fixture
def clock(monkeypatch):
    now = [1_000_000.0]
    monkeypatch.setattr(throttle.time, "time", lambda: now[0])
    return now


def failures():
    today = d.jordan_today_str()
    from database import extra_reports
    return [r for r in extra_reports.audit(today, "2999-01-01") if r[2] == "محاولة دخول فاشلة"]


def fail_until_locked(check):
    for _ in range(throttle.MAX_ATTEMPTS - 1):
        assert check() is None
    with pytest.raises(throttle.TooManyAttempts):
        check()


def test_login_locks_after_five_then_opens_again(clock):
    fail_until_locked(lambda: d.verify_login("admin", "x"))
    with pytest.raises(throttle.TooManyAttempts):
        d.verify_login("admin", "admin123")
    assert len(failures()) == throttle.MAX_ATTEMPTS
    clock[0] += throttle.LOCK_SECONDS + 1
    assert d.verify_login("admin", "admin123")


def test_success_resets_the_counter(clock):
    for _ in range(2):
        for _ in range(throttle.MAX_ATTEMPTS - 1):
            d.verify_login("admin", "x")
        assert d.verify_login("admin", "admin123")


def test_admin_approval_locks_separately_and_is_logged(clock):
    d.change_password(1, "secret9")
    fail_until_locked(lambda: d.verify_admin_password("x", 1, "خصم"))
    with pytest.raises(throttle.TooManyAttempts):
        d.verify_admin_password("secret9")
    assert d.verify_login("admin", "secret9")
    assert "خصم" in failures()[-1][3]


def test_login_screen_shows_the_wait(clock, dialogs):
    screen = LoginScreen(lambda user: pytest.fail("ما لازم يدخل"))
    for _ in range(throttle.MAX_ATTEMPTS):
        screen.username_input.setText("admin")
        screen.password_input.setText("x")
        screen.handle_login()
    assert dialogs.said("انتظر")
