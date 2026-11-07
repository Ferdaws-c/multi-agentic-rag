"""Background replies with cooperative cancellation and no Streamlit calls.

Only the UI thread publishes a completed result to chat history. Cancelling a
job permanently discards its result, even if a slow tool finishes afterwards.
"""
from contextlib import contextmanager
from dataclasses import dataclass
from threading import Event, RLock, Thread


class ChatCancelled(Exception):
    """The user stopped this reply."""


@dataclass(frozen=True)
class JobSnapshot:
    state: str
    progress: str
    result: dict | None
    error: str | None


class ChatJob:
    def __init__(self, session_id, model_name, prompt, work, set_busy):
        self.session_id, self.model_name, self.prompt = session_id, model_name, prompt
        self._work, self._set_busy = work, set_busy
        self._lock, self.cancelled, self.done = RLock(), Event(), Event()
        self._state, self._progress = "running", "Preparing your answer…"
        self._result = self._error = self._native_cancel = None

    def snapshot(self):
        with self._lock:
            return JobSnapshot(self._state, self._progress, self._result, self._error)

    def check_cancelled(self):
        if self.cancelled.is_set():
            raise ChatCancelled("Reply stopped.")

    def progress(self, label):
        self.check_cancelled()
        with self._lock:
            self._progress = str(label)

    @contextmanager
    def native_request(self, cancel):
        # Hold registration until before Request.__exit__, so cancellation
        # never touches a closed native handle.
        with self._lock:
            self.check_cancelled()
            self._native_cancel = cancel
        try:
            self.check_cancelled()
            yield
        finally:
            with self._lock:
                self._native_cancel = None

    def cancel(self):
        with self._lock:
            if self.cancelled.is_set():
                return
            self.cancelled.set()
            self._state, self._result = "cancelled", None
        # Repeat while winding down: Request.cancel() is a no-op before native
        # processing starts, so a single call could lose that small start race.
        Thread(target=self._cancel_native, name="space-stop", daemon=True).start()

    def _cancel_native(self):
        while not self.done.is_set():
            with self._lock:
                if self._native_cancel is not None:
                    try:
                        self._native_cancel()
                    except Exception:
                        pass  # The cancellation flag still prevents publication.
            self.done.wait(.05)

    def start(self):
        self._set_busy(True)
        try:
            Thread(target=self._run, name="space-reply", daemon=True).start()
        except BaseException:
            self._set_busy(False)
            raise
        return self

    def _run(self):
        try:
            self.check_cancelled()
            result = self._work(self)
            with self._lock:
                self.check_cancelled()
                self._result, self._state = result, "complete"
        except ChatCancelled:
            with self._lock:
                self._state, self._result = "cancelled", None
        except Exception as exc:
            with self._lock:
                if not self.cancelled.is_set():
                    self._error, self._state = str(exc), "error"
        finally:
            self._set_busy(False)
            self.done.set()
