"""Offscreen UI smoke tests: window opens, nav works, theme applies, add link."""
from __future__ import annotations

import pytest

from ytgrab import config
from ytgrab.ui.main_window import MainWindow


@pytest.fixture
def win(qapp, tmp_path):
    settings = config.ensure_defaults(config.Settings(
        download_dir=str(tmp_path / "downloads"), theme="green"))
    w = MainWindow(settings)
    w.show()
    qapp.processEvents()
    yield w
    w.queue.shutdown()
    w.close()


class TestMainWindow:
    def test_window_boots(self, win, qapp):
        assert win.windowTitle().startswith("YTGrab")
        assert win.home is not None
        assert win.pages.count() == 4

    def test_nav_all_pages(self, win, qapp):
        for key in ("history", "settings", "about", "home"):
            win._nav(key)
            qapp.processEvents()
        assert win.pages.currentIndex() == 0

    def test_theme_toggle_cycles_phosphor(self, win, qapp):
        before = win.settings.theme
        assert before in ("green", "amber")
        win._toggle_theme()
        qapp.processEvents()
        assert win.settings.theme != before
        assert win.settings.theme in ("green", "amber")
        config.save(win.settings)
        back = config.load()
        assert back.theme == win.settings.theme

    def test_add_download_populates_queue(self, win, qapp):
        url = "https://www.youtube.com/watch?v=abc123"
        win.home.url_input.setText(url)
        win.home._on_add_clicked()
        qapp.processEvents()
        assert len(win.queue.items) == 1
        assert win.queue.items[0].url == url
        assert win.queue.items[0].status is not None
        assert win.home.url_input.text() == ""  # cleared after add

    def test_add_rejects_non_youtube(self, win, qapp):
        win.home.url_input.setText("https://vimeo.com/12345")
        win.home._on_add_clicked()
        qapp.processEvents()
        assert len(win.queue.items) == 0
        assert "doesn't look like" in win.home.hint.text()
    def test_add_rejects_blank(self, win, qapp):
        win.home._on_add_clicked()
        qapp.processEvents()
        assert len(win.queue.items) == 0

    def test_pillbar_selects_format(self, win, qapp):
        win.home.pills.set_value("mp3")
        assert win.home.pills.value() == "mp3"
        win.home.pills.set_value("720p")
        assert win.home.pills.value() == "720p"
        win.home.pills.set_value("1080p")
        assert win.home.pills.value() == "1080p"

    def test_folder_displayed(self, win):
        assert win.home.folder_input.text() == win.settings.download_dir

    def test_chips_update(self, win, qapp):
        win._update_chips()
        assert win.home.chip_active.text().endswith("run")

    def test_history_page_lists_entries(self, win, qapp):
        from ytgrab import models
        it = models.DownloadItem(
            url="u", fmt=models.Format.MP3, folder="f",
            title="Song", status=models.Status.COMPLETED,
        )
        win.queue.append_history(it)
        win._nav("history")
        qapp.processEvents()
        assert win.page_history.table.rowCount() == 1
        needle = "song"
        win.page_history.search.setText(needle)
        qapp.processEvents()
        assert win.page_history.table.rowCount() == 1
        win.page_history.search.setText("zzz-nope")
        qapp.processEvents()
        assert win.page_history.table.rowCount() == 0

    def test_clear_history(self, win, qapp):
        from ytgrab import models
        it = models.DownloadItem(url="u", fmt=models.Format.MP3, folder="f", title="Song")
        win.queue.append_history(it)
        win.page_history._clear()
        qapp.processEvents()
        assert win.queue.history_entries() == []

    def test_settings_page_save(self, win, qapp):
        win.page_settings.spin.setValue(5)
        win.page_settings.pills.set_value("720p")
        s = win.page_settings.current()
        assert s.max_concurrent == 5
        assert s.default_format == "720p"
        win._save_settings(s)
        back = config.load()
        # theme-only save path can't change concurrency; real save goes
        # through _save_settings which persists the full object
        assert back.max_concurrent == s.max_concurrent


class TestThemeMigration:
    def test_dark_migrates_to_green(self):
        s = config.ensure_defaults(config.Settings(theme="dark"))
        assert s.theme == "green"

    def test_light_migrates_to_amber(self):
        s = config.ensure_defaults(config.Settings(theme="light"))
        assert s.theme == "amber"

    def test_blank_theme_defaults_green(self):
        s = config.ensure_defaults(config.Settings(theme=""))
        assert s.theme == "green"

    def test_garbage_theme_defaults_green(self):
        s = config.ensure_defaults(config.Settings(theme="neon-pink"))
        assert s.theme == "green"

    def test_green_amber_pass_through(self):
        assert config.ensure_defaults(
            config.Settings(theme="amber")).theme == "amber"
        assert config.ensure_defaults(
            config.Settings(theme="green")).theme == "green"


class TestTerminalCells:
    def test_ascii_bar_renders(self):
        from ytgrab.ui.cells import ascii_bar, BAR_WIDTH
        bar = ascii_bar(50.0)
        assert bar.startswith("█") and bar.endswith("░")
        assert len(bar) == BAR_WIDTH
        full = ascii_bar(100.0)
        assert "░" not in full
        # indeterminate → dashes
        assert ascii_bar(-1) == "-" * BAR_WIDTH

    def test_status_chip_labels_terminal(self):
        from ytgrab import models
        from ytgrab.ui.cells import status_chip
        assert status_chip(models.Status.DOWNLOADING)[0] == "xfer"
        assert status_chip(models.Status.COMPLETED)[0] == "done"
        assert status_chip(models.Status.ERROR)[0] == "fail"

    def test_phosphor_palettes_complete(self):
        from ytgrab.ui.theme import PALETTES
        assert set(PALETTES) == {"green", "amber"}
        for name, p in PALETTES.items():
            for key in ("text", "muted", "faint", "accent", "on_accent",
                        "ok", "err", "warn", "info", "phosphor"):
                assert p[key], f"{name} missing {key}"

    def test_blinking_cursor_exists(self, win):
        assert win.sidebar.cursor.text() in ("█", " ")
        # label cycles — prove the timer is wired
        assert win.sidebar._blink.isActive()


class TestFlickerFix:
    """Regression tests for the progress-bar flicker.

    The bug: every progress tick destroyed and recreated the row's cell
    widgets (chips, bar, actions), causing visible flicker at several
    updates/second.  The fix updates rows in place and coalesces repaints
    behind a 100ms timer.
    """

    def _downloading_row(self, win):
        from ytgrab import models
        it = win.queue.enqueue("https://www.youtube.com/watch?v=flicker1",
                                models.Format.P1080, "/tmp")
        it.status = models.Status.DOWNLOADING
        it.progress = 42.0
        it.speed = "2.0 MB/s"
        it.eta = 33
        win._rebuild_table()
        return it

    def test_progress_tick_keeps_widget_identity(self, win, qapp):
        """A progress tick must NOT recreate the row's cell widgets."""
        it = self._downloading_row(win)
        t = win.home.table
        bar_before = t.cellWidget(0, 3)
        actions_before = t.cellWidget(0, 6)
        chip_before = t.cellWidget(0, 1)

        it.progress = 43.5
        win.queue.item_updated.emit(it)   # same path a real hook takes
        qapp.processEvents()

        assert t.cellWidget(0, 3) is bar_before
        assert t.cellWidget(0, 6) is actions_before
        assert t.cellWidget(0, 1) is chip_before
        assert bar_before.bar.text().startswith("[█")

    def test_repaint_coalesced_by_timer(self, win, qapp):
        """Bursts of ticks collapse into one flush — the timer absorbs
        everything within PAINT_MS and only then repaints once."""
        it = self._downloading_row(win)
        t = win.home.table
        qapp.processEvents()
        # a burst of 20 ticks inside the window
        for pct in (43, 44, 45, 46, 47, 48, 49, 50, 51, 52,
                    53, 54, 55, 56, 57, 58, 59, 60, 61, 62):
            it.progress = pct
            win.queue.item_updated.emit(it)
        assert win._paint_timer.isActive()
        win._paint_timer.stop()          # freeze time before it fires
        bar_before = t.cellWidget(0, 3).bar.text()
        assert "62" not in t.cellWidget(0, 3).pct.text()  # not yet painted
        assert bar_before  # sanity

        win._flush_dirty_rows()          # single flush for the whole burst
        qapp.processEvents()
        assert t.cellWidget(0, 3).pct.text() == "62%"
        assert win._dirty_rows == {}

    def test_flush_skips_rows_removed_from_queue(self, win, qapp):
        """A dirty row deleted before flush must not be painted with new
        data — flush skips it (the full rebuild path removes the row)."""
        it = self._downloading_row(win)   # bar painted at 42%
        it.progress = 50.0
        win.queue.item_updated.emit(it)   # row becomes dirty
        qapp.processEvents()
        win.queue.items.remove(it)        # gone before the flush fires
        t = win.home.table
        row = win._row_for_id(it.id)
        assert row >= 0                   # row still exists physically…
        win._flush_dirty_rows()
        qapp.processEvents()
        # …but was skipped: still the pre-dirty value, not the new 50%
        assert t.cellWidget(row, 3).pct.text() == "42%"

    def test_progress_cell_noop_apply(self, win):
        """ProgressCell.apply with unchanged state must not touch the
        labels — the guard is what stops per-tick repaints."""
        from ytgrab.ui.cells import ProgressCell
        from ytgrab import models
        it = models.DownloadItem(url="u", fmt=models.Format.P1080, folder="f")
        it.status = models.Status.DOWNLOADING
        it.progress = 47.0
        cell = ProgressCell(it)
        before_bar, before_pct = cell.bar.text(), cell.pct.text()
        cell.apply(it)   # identical state → no-op
        assert cell.bar.text() == before_bar
        assert cell.pct.text() == before_pct

    def test_chip_update_pair_noop(self):
        from ytgrab.ui.widgets import Chip
        c = Chip("xfer", "bright")
        c.update_pair("xfer", "bright")   # identical → no polish cycle
        assert c.text() == "xfer" and c.kind() == "bright"
        c.update_pair("done", "ok")       # real change → applies
        assert c.text() == "done" and c.kind() == "ok"

    def test_row_action_handler_does_not_double_rebuild(self, win, qapp,
                                                        monkeypatch):
        """cancel/retry/remove rely on queue signals; the handler itself
        must not rebuild the table again (double repaint)."""
        calls = []
        monkeypatch.setattr(win, "_rebuild_table",
                            lambda: calls.append("rebuild"))
        real = win.queue.cancel_item
        win._row_action("cancel", "no-such-id")   # no item → no-op path
        assert calls == []
        win.queue.cancel_item = real
