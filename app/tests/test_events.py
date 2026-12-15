from dataclasses import dataclass

import pytest

from mediacenter.events import EventBus


@dataclass(frozen=True)
class Ping:
    value: int


@dataclass(frozen=True)
class Pong:
    value: int


def test_subscribers_receive_only_their_event_type() -> None:
    bus = EventBus()
    pings: list[Ping] = []
    pongs: list[Pong] = []
    bus.subscribe(Ping, pings.append)
    bus.subscribe(Pong, pongs.append)

    bus.publish(Ping(1))

    assert pings == [Ping(1)]
    assert pongs == []


def test_unsubscribe() -> None:
    bus = EventBus()
    received: list[Ping] = []
    unsubscribe = bus.subscribe(Ping, received.append)

    unsubscribe()
    unsubscribe()  # Sans effet la deuxième fois.
    bus.publish(Ping(1))

    assert received == []


def test_failing_subscriber_does_not_stop_the_others(caplog: pytest.LogCaptureFixture) -> None:
    bus = EventBus()
    received: list[Ping] = []

    def fail(_event: Ping) -> None:
        raise RuntimeError("boom")

    bus.subscribe(Ping, fail)
    bus.subscribe(Ping, received.append)

    bus.publish(Ping(1))

    assert received == [Ping(1)]
    assert "Ping" in caplog.text
