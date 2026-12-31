# -*- coding: utf-8 -*-
"""Nava thread."""

from typing import List, Dict, Any, Optional
import threading
from .params import Engine, SOUND_FILE_PLAY_ERROR
from .errors import NavaPlayError


class NavaThread(threading.Thread):
    """Nava custom thread."""

    def __init__(self, loop: bool, engine: Engine, *args: List[Any], **kwargs: Dict[str, Any]) -> None:
        """
        Init method.

        :param loop: sound thread loop flag
        :param engine: play engine
        :param args: arguments
        :param kwargs: keyword arguments
        """
        super(NavaThread, self).__init__(*args, **kwargs)
        self._play_process = None
        self._loop = loop
        self._force_stop = False
        self._engine = engine
        self._nava_exception = None

    @property
    def exception(self) -> Optional[Exception]:
        """Return the original playback exception or None if no error has occurred."""
        return self._nava_exception

    def _terminate_process(self) -> None:
        """Terminate play process and clean up its standard streams."""
        try:
            self._play_process.stdout.close()
            self._play_process.stdin.close()
            self._play_process.stderr.close()
        except Exception:  # nosec B110 - Best effort cleanup
            pass

        try:
            self._play_process.terminate()
            self._play_process.wait(timeout=1)
        except Exception:
            try:
                self._play_process.kill()
                self._play_process.wait()
            except Exception:  # nosec B110 - Best effort cleanup
                pass
        finally:
            self._play_process = None

    def run(self) -> None:
        """Run target function."""
        try:
            if self._target is not None:
                if self._engine in (Engine.WINSOUND, Engine.WINMM):
                    self._target(*self._args, **self._kwargs)
                else:
                    while True:
                        self._play_process = self._target(*self._args, **self._kwargs)
                        self._play_process.wait()
                        if not self._loop:
                            break
        except Exception as exc:
            self._nava_exception = exc
            raise NavaPlayError(SOUND_FILE_PLAY_ERROR)

    def stop(self) -> None:
        """Stop sound."""
        self._loop = False
        if self._engine == Engine.WINSOUND:
            import winsound
            winsound.PlaySound(None, winsound.SND_PURGE)
        elif self._engine == Engine.WINMM:
            self._force_stop = True
            # The alias is scoped to the MCI (Media Control Interface) context of the thread that created it.
            # So the main thread can't "see" the alias created in the worker thread.
        else:
            if self._play_process:
                self._terminate_process()
