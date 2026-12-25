import pytest

from fdai_investigator.rules import mentions

POOLS = ("thread pool", "worker pool", "node pool")


@pytest.mark.parametrize("text", [
    "timeout waiting for catalogue-api", "3 timeouts in a row", "TIMEOUT", "request_timeout after 4 s",
    "no errors before this, then a timeout", "SocketTimeoutException", "ReadTimeout raised", "HTTP/1.0 timeout",
    "upstream 10.0.0.0 timeout", "shard 0 timeout",
])
def test_a_stated_phrase_counts(text: str) -> None:
    assert mentions(text, "timeout")


@pytest.mark.parametrize("text", [
    "no timeout", "completed without a timeout", "0 timeouts", "never hit the timeout", "",
    "there wasn't a timeout", "timeout: none", "timeout = 0", "no SocketTimeout", "all calls fine",
])
def test_a_negated_or_absent_phrase_does_not_count(text: str) -> None:
    assert not mentions(text, "timeout")


@pytest.mark.parametrize(("text", "expected"), [
    ("max_pool_size reduced from 40 to 20", True), ("pool size cut", True), ("connection-pool resized", True),
    ("thread pool size raised", False), ("thread_pool_size raised", False), ("whirlpool theme enabled", False),
    ("maxPoolSize set to 20", True), ("scaled node pools", False), ("thread pools resized", False),
    ("threadPool resized", False), ("thread pool and connection pool resized", True),
])
def test_other_kinds_of_pool_are_not_the_connection_pool(text: str, expected: bool) -> None:
    assert mentions(text, "pool", POOLS) is expected


def test_a_false_value_after_the_phrase_is_not_support_and_joined_words_still_match() -> None:
    assert not mentions("connection pool exhausted: false", "connection pool exhausted")
    assert mentions("CrashLoopBackOff: back-off restarting", "crashloopbackoff")
