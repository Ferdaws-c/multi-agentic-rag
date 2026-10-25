"""Real worker threads verify Stop races, native cancellation and result isolation."""
from threading import Event
import unittest
from unittest.mock import Mock

from chat_jobs import ChatJob, ChatCancelled


class ChatJobTests(unittest.TestCase):
    def job(self, work):
        busy = Mock()
        job = ChatJob("conversation", "model", "question", work, busy).start()
        self.addCleanup(lambda: job.done.wait(2))
        return job, busy

    def test_work_runs_off_caller_and_publishes_only_when_complete(self):
        entered, release = Event(), Event()
        self.addCleanup(release.set)
        def work(job):
            job.progress("Searching documents…")
            entered.set()
            release.wait(2)
            return {"answer": "supported fact"}
        job, busy = self.job(work)
        self.assertTrue(entered.wait(1))
        self.assertEqual(job.snapshot().state, "running")
        self.assertIsNone(job.snapshot().result)
        self.assertEqual(job.snapshot().progress, "Searching documents…")
        release.set()
        self.assertTrue(job.done.wait(1))
        self.assertEqual(job.snapshot().result, {"answer": "supported fact"})
        self.assertEqual([call.args for call in busy.call_args_list], [(True,), (False,)])

    def test_stop_is_immediate_and_late_answer_never_becomes_visible(self):
        entered, release = Event(), Event()
        self.addCleanup(release.set)
        def work(job):
            entered.set()
            release.wait(2)  # A source tool without native cancellation support.
            return {"answer": "late answer"}
        job, busy = self.job(work)
        self.assertTrue(entered.wait(1))
        job.cancel()
        job.cancel()
        self.assertEqual(job.snapshot().state, "cancelled")
        self.assertIsNone(job.snapshot().result)
        self.assertFalse(job.done.is_set())
        release.set()
        self.assertTrue(job.done.wait(1))
        self.assertEqual(job.snapshot().state, "cancelled")
        self.assertIsNone(job.snapshot().result)
        self.assertEqual(busy.call_args_list[-1].args, (False,))

    def test_stop_cancels_registered_native_request_before_it_finishes(self):
        entered, native_cancelled = Event(), Event()
        def work(job):
            with job.native_request(native_cancelled.set):
                entered.set()
                native_cancelled.wait(2)
                job.check_cancelled()
            return {"answer": "must not appear"}
        job, _ = self.job(work)
        self.assertTrue(entered.wait(1))
        job.cancel()
        self.assertTrue(native_cancelled.wait(1))
        self.assertTrue(job.done.wait(1))
        self.assertEqual(job.snapshot().state, "cancelled")

    def test_no_more_work_can_start_after_stop(self):
        entered, release = Event(), Event()
        self.addCleanup(release.set)
        second_call = Mock()
        def work(job):
            entered.set()
            release.wait(2)
            job.progress("Next source")
            second_call()
        job, _ = self.job(work)
        self.assertTrue(entered.wait(1))
        job.cancel()
        release.set()
        self.assertTrue(job.done.wait(1))
        second_call.assert_not_called()

    def test_stop_after_completion_before_publication_discards_result(self):
        job, _ = self.job(lambda _: {"answer": "completed but not published"})
        self.assertTrue(job.done.wait(1))
        job.cancel()
        self.assertEqual(job.snapshot().state, "cancelled")
        self.assertIsNone(job.snapshot().result)

    def test_failure_is_reported_and_releases_memory_guard(self):
        def work(_):
            raise ValueError("model unavailable")
        job, busy = self.job(work)
        self.assertTrue(job.done.wait(1))
        self.assertEqual(job.snapshot().state, "error")
        self.assertEqual(job.snapshot().error, "model unavailable")
        self.assertEqual(busy.call_args_list[-1].args, (False,))

    def test_cancellation_does_not_affect_another_job(self):
        entered, release = Event(), Event()
        self.addCleanup(release.set)
        def work(job):
            entered.set()
            release.wait(2)
            job.check_cancelled()
        first, _ = self.job(work)
        self.assertTrue(entered.wait(1))
        second, _ = self.job(lambda _: {"answer": "other conversation"})
        first.cancel()
        release.set()
        self.assertTrue(first.done.wait(1))
        self.assertTrue(second.done.wait(1))
        self.assertEqual(second.snapshot().state, "complete")


if __name__ == "__main__":
    unittest.main()
