"""Unit tests for models, config, history, engine, playlist helpers."""
from __future__ import annotations

from ytgrab import config, engine, history, models, playlist as playlist_mod


# ---------------------------------------------------------------------------
# models
# ---------------------------------------------------------------------------

class TestModels:
    def test_format_enum_values(self):
        assert models.Format.P720.value == "720p"
        assert models.Format.P1080.value == "1080p"
        assert models.Format.MP3.value == "mp3"

    def test_format_labels(self):
        assert models.Format.MP3.label == "MP3 audio"
        assert models.Format.P1080.label == "1080p Full HD"

    def test_status_flags(self):
        assert models.Status.DOWNLOADING.is_busy
        assert models.Status.PROCESSING.is_busy
        assert models.Status.RESOLVING.is_busy
        assert not models.Status.COMPLETED.is_busy
        assert models.Status.QUEUED.is_pending
        assert not models.Status.QUEUED.is_busy

    def test_apply_status_completed_sets_progress(self):
        it = models.DownloadItem(url="u", fmt=models.Format.P720, folder="f")
        it.apply_status(models.Status.COMPLETED)
        assert it.progress == 100.0
        assert it.finished_at > 0

    def test_apply_progress(self):
        it = models.DownloadItem(url="u", fmt=models.Format.P720, folder="f")
        it.apply_progress(42.5, "1.5 MB/s", 90, "10 MB", "4 MB")
        assert it.progress == 42.5
        assert it.speed == "1.5 MB/s"
        it.eta == 90
        assert it.total == "10 MB"

    def test_human_bytes(self):
        assert models.human_bytes(0) == "—"
        assert models.human_bytes(512) == "512 B"
        assert models.human_bytes(2048) == "2.0 KB"
        assert models.human_bytes(5 * 1024**3) == "5.0 GB"

    def test_human_speed_empty(self):
        assert models.human_speed(0) == ""
        assert models.human_speed(None) == ""
        assert models.human_speed(1024 * 10) == "10.0 KB/s"

    def test_human_eta(self):
        assert models.human_eta(None) == "—"
        assert models.human_eta(-1) == "—"
        assert models.human_eta(59) == "59s"
        assert models.human_eta(125) == "2m 05s"
        assert models.human_eta(3600 + 120 + 3) == "1h 02m"

    def test_human_duration(self):
        assert models.human_duration(0) == "—"
        assert models.human_duration(75) == "1:15"
        assert models.human_duration(3725) == "1:02:05"


# ---------------------------------------------------------------------------
# config
# ---------------------------------------------------------------------------

class TestConfig:
    def test_ensure_defaults_fills_blank(self):
        s = config.Settings()
        s = config.ensure_defaults(s)
        assert s.download_dir
        assert s.default_format in ("720p", "1080p", "mp3")
        assert 1 <= s.max_concurrent <= 8
        assert s.theme in ("green", "amber")

    def test_ensure_defaults_clamps_concurrency(self):
        s = config.Settings(max_concurrent=99)
        assert config.ensure_defaults(s).max_concurrent == 8
        s2 = config.Settings(max_concurrent=0)
        assert config.ensure_defaults(s2).max_concurrent >= 1

    def test_ensure_defaults_rejects_bad_format(self):
        s = config.Settings(default_format="4k")
        assert config.ensure_defaults(s).default_format in ("720p", "1080p", "mp3")

    def test_save_load_roundtrip(self, tmp_path):
        s = config.Settings(download_dir="/tmp/x", default_format="mp3", max_concurrent=2)
        config.save(s)
        loaded = config.load()
        assert loaded.download_dir == "/tmp/x"
        assert loaded.default_format == "mp3"
        assert loaded.max_concurrent == 2

    def test_load_missing_file_returns_defaults(self):
        s = config.load()
        assert s.default_format == "1080p"  # dataclass default

    def test_load_corrupt_json(self, tmp_path, monkeypatch):
        from ytgrab import paths
        paths.config_file().write_text("{not json")
        s = config.load()
        assert isinstance(s, config.Settings)  # falls back, never raises

    def test_from_dict_ignores_unknown_keys(self):
        s = config.Settings.from_dict({"download_dir": "d", "bogus": 1})
        assert s.download_dir == "d"
        assert not hasattr(s, "bogus")


# ---------------------------------------------------------------------------
# history
# ---------------------------------------------------------------------------

class TestHistory:
    def _item(self, status=models.Status.COMPLETED, title="T", i=0):
        return models.DownloadItem(
            url=f"https://youtube.com/watch?v=x{i}", fmt=models.Format.P1080,
            folder="/dl", title=title, status=status,
        )

    def test_save_load_roundtrip(self):
        items = [self._item(i=i) for i in range(3)]
        history.save(items)
        back = history.load()
        assert len(back) == 3
        assert back[0].title == "T"
        assert back[0].fmt is models.Format.P1080
        assert back[0].status is models.Status.COMPLETED

    def test_add_dedupes_same_id(self):
        items = [self._item(i=1)]
        items = history.add(items, items[0])  # same item again
        assert len(items) == 1

    def test_add_keeps_newest_last_and_caps(self):
        out = []
        for i in range(history.MAX_ENTRIES + 10):
            out = history.add(out, self._item(title=f"t{i}", i=i))
        assert len(out) == history.MAX_ENTRIES
        history.save(out)
        back = history.load()
        assert len(back) == history.MAX_ENTRIES
        # newest last
        assert back[-1].title == f"t{history.MAX_ENTRIES + 9}"

    def test_load_corrupt(self, tmp_path):
        from ytgrab import paths
        paths.history_file().write_text("[broken")
        assert history.load() == []

    def test_clear(self):
        history.save([self._item()])
        history.clear()
        assert history.load() == []


# ---------------------------------------------------------------------------
# engine
# ---------------------------------------------------------------------------

class TestEngine:
    def test_ydl_format_720(self):
        s = engine.ydl_format(models.Format.P720)
        assert "bestvideo[height<=720]" in s
        assert "bestaudio" in s
        assert s.endswith("best")

    def test_ydl_format_1080(self):
        s = engine.ydl_format(models.Format.P1080)
        assert "bestvideo[height<=1080]" in s

    def test_ydl_format_mp3_prefers_bestaudio(self):
        s = engine.ydl_format(models.Format.MP3)
        assert s == "bestaudio/best"

    def test_build_opts_mp3_postprocessor(self):
        it = models.DownloadItem(url="u", fmt=models.Format.MP3, folder="/dl")
        opts = engine.build_opts(it, progress_hooks=[])
        assert opts["format"] == "bestaudio/best"
        assert opts["postprocessors"][0]["preferredcodec"] == "mp3"
        assert "outtmpl" in opts and "/dl/" in opts["outtmpl"]["default"]
        assert opts["noplaylist"] is True

    def test_build_opts_video_merges_mp4(self):
        it = models.DownloadItem(url="u", fmt=models.Format.P1080, folder="/dl")
        opts = engine.build_opts(it, progress_hooks=[])
        assert opts["merge_output_format"] == "mp4"
        assert any(pp["key"] == "FFmpegMetadata"
                   for pp in opts["postprocessors"])

    def test_build_opts_playlist_items_overrides(self):
        it = models.DownloadItem(url="u", fmt=models.Format.P720, folder="/dl")
        opts = engine.build_opts(it, progress_hooks=[], playlist_items="1-3")
        assert opts["noplaylist"] is False
        assert opts["playlist_items"] == "1-3"

    def test_parse_hook_downloading(self):
        pct, speed, eta, total, got = engine.parse_hook({
            "status": "downloading",
            "downloaded_bytes": 500,
            "total_bytes": 1000,
            "speed": 250,
            "eta": 40,
        })
        assert pct == 50.0
        assert speed.endswith("/s")
        assert eta == 40
        assert total == "1000 B"
        assert got == "500 B"

    def test_parse_hook_estimated_total(self):
        pct, *_ = engine.parse_hook({
            "status": "downloading",
            "downloaded_bytes": 700,
            "total_bytes_estimate": 1000,
        })
        assert pct == 70.0

    def test_parse_hook_fragment_pct(self):
        pct, *_ = engine.parse_hook({
            "status": "downloading",
            "fragment_index": 3,
            "fragment_count": 4,
        })
        assert pct == 75.0

    def test_parse_hook_non_downloading(self):
        out = engine.parse_hook({"status": "finished"})
        assert out[0] == -1.0

    def test_parse_hook_no_speed_eta(self):
        pct, speed, eta, total, got = engine.parse_hook({
            "status": "downloading", "downloaded_bytes": 10, "total_bytes": 100,
        })
        assert speed == ""
        assert eta == -1


# ---------------------------------------------------------------------------
# playlist URL parsing
# ---------------------------------------------------------------------------

class TestPlaylistParsing:
    def test_is_playlist_url(self):
        assert playlist_mod.is_playlist_url(
            "https://www.youtube.com/playlist?list=PL123")
        assert playlist_mod.is_playlist_url(
            "https://www.youtube.com/watch?v=abc&list=PL123&index=2")
        assert not playlist_mod.is_playlist_url(
            "https://www.youtube.com/watch?v=abc")
        assert not playlist_mod.is_playlist_url("")

    def test_looks_like_youtube(self):
        assert playlist_mod.looks_like_youtube("https://www.youtube.com/watch?v=x")
        assert playlist_mod.looks_like_youtube("http://youtu.be/x")
        assert not playlist_mod.looks_like_youtube("https://vimeo.com/123")
        assert not playlist_mod.looks_like_youtube("youtube.com")  # no http
        assert not playlist_mod.looks_like_youtube("")

    def test_extract_video_id(self):
        assert playlist_mod.extract_video_id(
            "https://www.youtube.com/watch?v=dQw4w9WgXcQ") == "dQw4w9WgXcQ"
        assert playlist_mod.extract_video_id(
            "https://youtu.be/dQw4w9WgXcQ?t=30") == "dQw4w9WgXcQ"
        assert playlist_mod.extract_video_id(
            "https://www.youtube.com/shorts/abcdefghijk") == "abcdefghijk"
        assert playlist_mod.extract_video_id("https://www.youtube.com/playlist?list=PL") == ""

    def test_normalize(self):
        assert playlist_mod.normalize(
            "https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=5s&list=x") == \
            "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
        assert playlist_mod.normalize("https://youtu.be/dQw4w9WgXcQ") == \
            "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
        # non-watch URLs pass through unchanged
        assert playlist_mod.normalize(
            "https://www.youtube.com/playlist?list=PLxyz") == \
            "https://www.youtube.com/playlist?list=PLxyz"
