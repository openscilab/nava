"""Test playback threads without starting audio backends."""

from queue import Queue
from threading import Barrier, Thread
from unittest.mock import Mock, patch

import pytest

from nava import Engine, NavaPlayError, params, play
from nava.thread import NavaThread


def test_async_wait_error():
    """Keep the original wait error after joining the failed thread."""
    error = OSError("mock wait failed")
    failures = Queue()
    process = Mock()
    process.wait.side_effect = error
    with patch.dict(params._play_threads_map, clear=True), patch.object(params, "_play_threads_counter", 0), \
            patch("nava.core._play_proc_alsa", return_value=process), patch("threading.excepthook", failures.put):
        sound_id = play(__file__, async_mode=True, engine=Engine.ALSA)
        assert isinstance(sound_id, int)
        failure = failures.get(timeout=5)
        assert failure.exc_type is NavaPlayError
        worker = failure.thread
        assert isinstance(worker, Thread)
        assert worker.join(timeout=5) is None
        assert not worker.is_alive()
        assert worker.exception is error
        assert isinstance(worker.exception, OSError)
        assert str(worker.exception) == "mock wait failed"


def test_concurrent_threads():
    """Keep simultaneous successes and failures independent."""
    barrier = Barrier(3)
    results = [ValueError("first"), None, RuntimeError("last")]

    def backend(error):
        barrier.wait(timeout=5)
        if error is not None:
            raise error

    with patch("threading.excepthook") as hook:
        workers = [NavaThread(False, Engine.WINMM, target=backend, args=(error,)) for error in results]
        for worker in workers:
            assert worker.exception is None
            worker.start()
        for worker, error in zip(workers, results):
            worker.join(timeout=10)
            assert not worker.is_alive()
            assert worker.exception is error
        assert hook.call_count == 2


def test_sync_error():
    """Preserve synchronous error wrapping."""
    error = ValueError("mock backend failed")
    with patch("nava.core._play_proc_alsa", side_effect=error), pytest.raises(NavaPlayError) as caught:
        play(__file__, engine=Engine.ALSA)
    assert caught.value.__context__ is error
