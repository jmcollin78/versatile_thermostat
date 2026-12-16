# pylint: disable=line-too-long
""" Tests de EMA calculation"""
from datetime import datetime, timedelta, timezone

from custom_components.versatile_thermostat.ema import ExponentialMovingAverage

# A fixed clock keeps the sequence of measurements deterministic
TZ = timezone(timedelta(hours=1))
START = datetime(2024, 1, 15, 8, 0, 0, tzinfo=TZ)


def create_ema(halflife: float = 300, precision: int = 1, max_alpha: float = 0.5) -> ExponentialMovingAverage:
    """The EMA under test: a five minute half life and a one decimal precision"""
    return ExponentialMovingAverage("test", halflife, TZ, precision, max_alpha)


def test_ema_basics():
    """Test the EMA calculation with basic features"""

    the_ema = create_ema()
    assert the_ema

    current_timestamp = START
    # First initialization
    assert the_ema.calculate_ema(20, current_timestamp) == 20

    current_timestamp = current_timestamp + timedelta(minutes=1)
    # One minute later, same temperature. EMA temperature should not have change
    assert the_ema.calculate_ema(20, current_timestamp) == 20

    # Too short measurement should be ignored
    assert the_ema.calculate_ema(2000, current_timestamp) == 20

    current_timestamp = current_timestamp + timedelta(seconds=4)
    assert the_ema.calculate_ema(20, current_timestamp) == 20

    # a new normal measurement 5 minutes later
    current_timestamp = current_timestamp + timedelta(minutes=5)
    ema = the_ema.calculate_ema(25, current_timestamp)
    assert ema > 20
    assert ema == 22.5

    # a big change in a short time does have a limited effect
    current_timestamp = current_timestamp + timedelta(seconds=5)
    ema = the_ema.calculate_ema(30, current_timestamp)
    assert ema > 22.5
    assert ema < 23
    assert ema == 22.6


def test_ema_ignores_a_missing_measurement_or_timestamp(caplog):
    """A missing measurement or timestamp keeps the current EMA and is reported"""

    the_ema = create_ema()
    assert the_ema.calculate_ema(20, START) == 20

    assert the_ema.calculate_ema(None, START + timedelta(minutes=5)) is None
    assert the_ema.calculate_ema(25, None) == 25

    # neither the value nor the timestamp of the last valid measurement have moved
    assert the_ema.calculate_ema(20, START + timedelta(minutes=5)) == 20
    assert "Cannot calculate EMA" in caplog.text


def test_ema_ignores_a_timestamp_older_than_the_last_one():
    """A measurement older than the last one is ignored instead of shortening the half life"""

    the_ema = create_ema()
    assert the_ema.calculate_ema(20, START) == 20

    # the measurement is dated before the last one: its decay is negative
    assert the_ema.calculate_ema(30, START - timedelta(minutes=5)) == 20
    # the reference timestamp has not been moved backwards
    assert the_ema.calculate_ema(25, START + timedelta(minutes=5)) == 22.5


def test_ema_alpha_is_capped():
    """A measurement arriving long after the last one does not replace the whole EMA"""

    the_ema = create_ema(max_alpha=0.5)
    assert the_ema.calculate_ema(20, START) == 20

    # one hour later the natural alpha is close to 1, the cap keeps it at 0.5
    assert the_ema.calculate_ema(30, START + timedelta(hours=1)) == 25
