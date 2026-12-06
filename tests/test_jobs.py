import os
import queue
import tempfile
import threading
import unittest

from yt_dlp.utils import DownloadCancelled

from core.downloader import Progress, ProgressTracker
from core.jobs import COMPLETED, DOWNLOADING, FAILED, PENDING, DownloadManager, friendly_error
from core.store import Store


def wait_finished(events: queue.Queue, timeout: float = 5.0) -> None:
    while True:
        if events.get(timeout=timeout)[0] == "finished":
            return


class ManagerTests(unittest.TestCase):
    def make(self, downloader):
        ev: queue.Queue = queue.Queue()
        return DownloadManager("C:\\ff", ev, downloader), ev

    def test_sequential_and_each_job_runs_once(self):
        calls = []
        def fake(job, out, ff, on_info=None, cancel=None, **kw):
            calls.append(job["name"]); on_info(Progress(50.0, 1000.0, 3)); return out
        m, ev = self.make(fake)
        for n in "abc":
            m.add(n, "u", "720p (HD MP4)")
        self.assertTrue(m.start("out"))
        wait_finished(ev)
        self.assertEqual(sorted(calls), ["a", "b", "c"])  # all 3 ran, order depends on worker count
        self.assertEqual(m.counts()[COMPLETED], 3)
        self.assertEqual(m.jobs[0].percent, 100.0)

    def test_failure_does_not_block_queue(self):
        def fake(job, out, ff, on_info=None, cancel=None, **kw):
            if job["name"] == "bad":
                raise RuntimeError("ERROR: [youtube] x: Video unavailable")
            return out
        m, ev = self.make(fake)
        for n in ("ok1", "bad", "ok2"):
            m.add(n, "u", "720p (HD MP4)")
        m.start("out"); wait_finished(ev)
        statuses = {j.name: j.status for j in m.jobs}
        self.assertEqual(statuses["ok1"], COMPLETED)
        self.assertEqual(statuses["bad"], FAILED)
        self.assertEqual(statuses["ok2"], COMPLETED)
        self.assertIn(m.jobs[1].error, ["Video unavailable", "Video unavailable (deleted, private or blocked)"])
        self.assertEqual(m.retry_failed(), 1)
        self.assertEqual(m.jobs[1].status, PENDING)

    def test_stop_returns_current_job_to_pending(self):
        started = threading.Event()
        def fake(job, out, ff, on_info=None, cancel=None, **kw):
            started.set()
            cancel.wait(5)
            raise DownloadCancelled("x")
        m, ev = self.make(fake)
        m.add("a", "u", "720p (HD MP4)"); m.add("b", "u", "720p (HD MP4)")
        m.start("out"); started.wait(2); m.stop(); wait_finished(ev)
        self.assertTrue(all(j.status == PENDING for j in m.jobs))
        self.assertFalse(m.running)

    def test_remove_and_clear(self):
        m, _ = self.make(lambda *a, **k: "")
        a = m.add("a", "u", "720p (HD MP4)"); b = m.add("b", "u", "720p (HD MP4)")
        b.status = DOWNLOADING
        self.assertTrue(m.remove(a.id))
        self.assertFalse(m.remove(b.id))  # cannot remove an active download
        b.status = COMPLETED
        m.clear_finished()
        self.assertEqual(m.jobs, [])

    def test_start_with_nothing_pending(self):
        m, _ = self.make(lambda *a, **k: "")
        self.assertFalse(m.start("out"))

    def test_job_labels(self):
        m, _ = self.make(lambda *a, **k: "")
        self.assertEqual((m.add("a", "u", "Audio Only (MP3)").fmt, m.jobs[0].quality), ("MP3", "Audio"))
        self.assertEqual((m.add("b", "u", "1080p (Full HD MP4)").fmt, m.jobs[1].quality), ("MP4", "1080p"))


class ProgressTrackerTests(unittest.TestCase):
    def test_two_streams_give_overall_progress(self):
        t = ProgressTracker()
        info = {"requested_formats": [{}, {}]}
        p = t.update({"status": "downloading", "downloaded_bytes": 50, "total_bytes": 100, "info_dict": info, "speed": 2e6, "eta": 4})
        self.assertAlmostEqual(p.percent, 25.0)
        self.assertEqual((p.speed, p.eta), (2e6, 4))
        p = t.update({"status": "finished", "info_dict": info})
        self.assertEqual((p.percent, p.finalizing), (50.0, False))
        p = t.update({"status": "downloading", "downloaded_bytes": 100, "total_bytes": 100, "info_dict": info})
        self.assertAlmostEqual(p.percent, 99.9)
        p = t.update({"status": "finished", "info_dict": info})
        self.assertEqual((p.percent, p.finalizing), (100.0, True))

    def test_single_stream(self):
        t = ProgressTracker()
        p = t.update({"status": "downloading", "downloaded_bytes": 10, "total_bytes": 40, "info_dict": {}})
        self.assertAlmostEqual(p.percent, 25.0)


class ErrorTests(unittest.TestCase):
    def test_friendly(self):
        self.assertEqual(friendly_error(Exception("Private video. Sign in")), "This video is private")
        self.assertIn("Network", friendly_error(Exception("<urlopen error getaddrinfo failed>")))
        self.assertEqual(friendly_error(Exception("")), "Unknown error")
        self.assertIn("unavailable", friendly_error(Exception("[youtube] AAA: This video is unavailable")).lower())
        self.assertIn("isn't supported", friendly_error(Exception("ERROR: Unsupported URL: https://example.com/")))
        self.assertLessEqual(len(friendly_error(Exception("x" * 500))), 91)


class StoreTests(unittest.TestCase):
    def test_roundtrip_and_limits(self):
        with tempfile.TemporaryDirectory() as d:
            s = Store(d)
            s.settings["out_dir"] = "D:\\vids"; s.save_settings()
            s.add_history("T", "https://u", "720p (HD MP4)", "D:\\vids")
            s2 = Store(d)
            self.assertEqual(s2.settings["out_dir"], "D:\\vids")
            self.assertEqual(s2.history[0]["title"], "T")
            for i in range(250):
                s2.add_history(str(i), "u", "r")
            self.assertEqual(len(s2.history), 200)
            self.assertEqual(s2.history[0]["title"], "249")

    def test_corrupt_files_fall_back_to_defaults(self):
        with tempfile.TemporaryDirectory() as d:
            for n in ("settings.json", "history.json"):
                open(os.path.join(d, n), "w").write("{not json")
            s = Store(d)
            self.assertEqual(s.history, [])
            self.assertIn("out_dir", s.settings)

    def test_unknown_resolution_reset(self):
        with tempfile.TemporaryDirectory() as d:
            open(os.path.join(d, "settings.json"), "w").write('{"resolution": "9999p"}')
            self.assertEqual(Store(d).settings["resolution"], "Best Video (MP4)")


if __name__ == "__main__":
    unittest.main()
