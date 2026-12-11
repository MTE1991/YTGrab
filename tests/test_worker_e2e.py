"""End-to-end worker tests against a local HTTP server (no YouTube needed).

Real yt-dlp runs against a local server that serves genuine MP4 files
(generated with ffmpeg), so the whole chain is exercised: queue → worker →
yt-dlp → progress hooks → FFmpeg postprocessing → history.  A slow-drip
endpoint makes mid-download cancellation deterministic.
"""
from __future__ import annotations

import http.server
import os
import subprocess
import threading
import time

import pytest

from PyQt5.QtCore import QCoreApplication

from ytgrab import config, models
from ytgrab.queue_manager import QueueManager


# ---------------------------------------------------------------------------
# payload: a real, small MP4 with audio (ffmpeg test pattern + sine wave)
# ---------------------------------------------------------------------------

def _make_mp4(path: str) -> None:
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error",
         "-f", "lavfi", "-i", "testsrc=duration=6:size=320x240:rate=15",
         "-f", "lavfi", "-i", "sine=frequency=440:duration=6",
         "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac",
         "-pix_fmt", "yuv420p", path],
        check=True, stdout=subprocess.DEVNULL)


class Handler(http.server.BaseHTTPRequestHandler):
    """Serves the MP4: fast at /video.mp4, drip-fed at /slow.mp4."""

    protocol_version = "HTTP/1.1"
    data = b""
    slow = False

    def do_GET(self):
        payload = self.data
        self.send_response(200)
        self.send_header("Content-Type", "video/mp4")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Accept-Ranges", "bytes")
        self.end_headers()
        if self.slow:
            for i in range(0, len(payload), 32_000):
                self.wfile.write(payload[i:i + 32_000])
                time.sleep(0.05)
        else:
            self.wfile.write(payload)

    def log_message(self, *a):
        pass


@pytest.fixture(scope="module")
def mp4_bytes(tmp_path_factory):
    path = str(tmp_path_factory.mktemp("media") / "clip.mp4")
    _make_mp4(path)
    with open(path, "rb") as f:
        return f.read()


@pytest.fixture
def local_server(mp4_bytes):
    Handler.data = mp4_bytes
    Handler.slow = False
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


@pytest.fixture
def slow_server(mp4_bytes):
    Handler.data = mp4_bytes
    Handler.slow = True
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    yield f"http://127.0.0.1:{srv.server_address[1]}/slow.mp4"
    srv.shutdown()


def _wait(qapp, item, *statuses, timeout=30):
    """Pump the event loop until item reaches one of `statuses`."""
    app = QCoreApplication.instance()
    deadline = time.time() + timeout
    while time.time() < deadline:
        app.processEvents()
        if item.status in statuses:
            return True
        time.sleep(0.03)
    return False


class TestWorkerE2E:
    def test_full_download_flow(self, qapp, local_server, tmp_path):
        folder = str(tmp_path / "downloads")
        os.makedirs(folder, exist_ok=True)

        settings = config.ensure_defaults(config.Settings(
            download_dir=folder, max_concurrent=2))
        qm = QueueManager(settings)

        item = qm.enqueue(local_server + "/video.mp4",
                          models.Format.P1080, folder)
        qm.pump()

        assert _wait(qapp, item, models.Status.COMPLETED, models.Status.ERROR)
        assert item.status is models.Status.COMPLETED, item.error
        assert item.title, "worker never resolved a title"
        assert item.final_path and os.path.isfile(item.final_path)
        assert os.path.getsize(item.final_path) > 1000
        assert qm.history_entries()
        assert qm.stats["done"] == 1
        qm.shutdown()

    def test_mp3_flow_produces_audio(self, qapp, local_server, tmp_path):
        import shutil
        if not shutil.which("ffmpeg"):
            pytest.skip("ffmpeg not installed")
        folder = str(tmp_path / "mp3s")
        os.makedirs(folder, exist_ok=True)
        settings = config.ensure_defaults(config.Settings(
            download_dir=folder, max_concurrent=1))
        qm = QueueManager(settings)

        item = qm.enqueue(local_server + "/video.mp4",
                          models.Format.MP3, folder)
        qm.pump()

        assert _wait(qapp, item, models.Status.COMPLETED, models.Status.ERROR)
        assert item.status is models.Status.COMPLETED, item.error
        assert item.final_path.endswith(".mp3")
        # ffprobe double-check: genuinely audio-only
        out = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "stream=codec_type",
             "-of", "csv=p=0", item.final_path],
            capture_output=True, text=True)
        types = out.stdout.split()
        assert "audio" in types and "video" not in types, out.stdout
        qm.shutdown()

    def test_cancel_mid_download(self, qapp, slow_server, tmp_path):
        folder = str(tmp_path / "cancels")
        os.makedirs(folder, exist_ok=True)
        settings = config.ensure_defaults(config.Settings(
            download_dir=folder, max_concurrent=1))
        qm = QueueManager(settings)

        item = qm.enqueue(slow_server, models.Format.P1080, folder)
        qm.pump()

        # wait for real transfer, then cancel
        assert _wait(qapp, item, models.Status.DOWNLOADING, timeout=15), \
            "download never started"
        qm.cancel_item(item.id)
        assert _wait(qapp, item, models.Status.CANCELLED, timeout=15)
        assert item.status is models.Status.CANCELLED
        # a resumable .part file should remain
        parts = [f for f in os.listdir(folder) if f.endswith(".part")]
        assert parts, "no .part file left for resume"
        qm.shutdown()

    def test_failed_url_lands_in_history_with_message(self, qapp, tmp_path):
        folder = str(tmp_path / "fails")
        os.makedirs(folder, exist_ok=True)
        settings = config.ensure_defaults(config.Settings(
            download_dir=folder, max_concurrent=1))
        qm = QueueManager(settings)

        item = qm.enqueue("http://127.0.0.1:9/unreachable.mp4",
                          models.Format.P720, folder)
        qm.pump()

        assert _wait(qapp, item, models.Status.ERROR, timeout=40)
        assert item.error
        assert any(e.id == item.id for e in qm.history_entries())
        # retry re-queues it
        assert qm.retry_item(item.id) is True
        assert item.status is models.Status.QUEUED
        qm.shutdown()
