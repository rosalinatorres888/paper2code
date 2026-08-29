"""The runner must refuse before binding, so a bad config leaves no zombie."""
import socket

from run import port_owner


def test_port_owner_false_when_nothing_listening():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        free_port = s.getsockname()[1]
    assert port_owner(free_port) is False


def test_port_owner_true_when_something_listens():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        s.listen(1)
        assert port_owner(s.getsockname()[1]) is True
