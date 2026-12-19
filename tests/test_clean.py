"""Exercise discovery and cleanup without touching the real user's files."""
import contextlib
import importlib.machinery
import importlib.util
import io
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch


SCRIPT = Path(__file__).resolve().parents[1] / "omarchy-clean"
loader = importlib.machinery.SourceFileLoader("omarchy_clean", str(SCRIPT))
spec = importlib.util.spec_from_loader(loader.name, loader)
clean = importlib.util.module_from_spec(spec)
sys.modules[loader.name] = clean
loader.exec_module(clean)


class CleanupTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.enterContext(patch.multiple(
            clean, HOME=self.home, CACHE=self.home / ".cache",
            CONFIG=self.home / ".config", PAC=self.home / "packages",
            CORES=self.home / "cores", DBLOCK=self.home / "db.lck",
        ))
        self.enterContext(patch.object(clean, "mounts", return_value=set()))
        self.enterContext(patch.object(clean, "processes", return_value=(set(), set())))
        self.query = self.enterContext(patch.object(clean, "query", return_value=b""))
        self.runner = self.enterContext(patch.object(
            clean.subprocess, "run", side_effect=AssertionError("Unexpected external command")
        ))
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))

    def file(self, relative, data=b"cache data"):
        path = self.home / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def rows(self):
        return {row.key: row for row in clean.scan()}

    def test_only_selected_cache_is_removed(self):
        thumbnail = self.file(".cache/thumbnails/photo.jpg")
        bookmarks = self.file(".config/google-chrome/Default/Bookmarks")
        other = self.file(".cache/mesa_shader_cache/shader")
        (thumbnail.parent / "link").symlink_to(bookmarks)
        self.assertEqual(clean.apply([self.rows()["thumbs"]]), 0)
        self.assertFalse(thumbnail.exists())
        self.assertTrue(bookmarks.exists())
        self.assertTrue(other.exists())
        self.runner.assert_not_called()

    def test_skip_changes_after_preview(self):
        an_item = self.file(".cache/thumbnails/first")
        selected = self.rows()["thumbs"]
        another = self.file(".cache/thumbnails/second")
        self.assertEqual(clean.apply([selected]), 1)
        self.assertTrue(an_item.exists() and another.exists())

    def test_protected_targets(self):
        important = self.file("projects/demo/keep")
        clean.CACHE.mkdir()
        (clean.CACHE / "thumbnails").symlink_to(important.parent)
        self.file(".cache/mesa_shader_cache/.git/HEAD")
        self.file(".cache/google-chrome/page")
        opened = self.file(".cache/go-build/build")
        self.file(".cache/uv/wheel")
        with patch.object(clean, "processes", return_value=({"chrome"}, {str(opened)})), \
                patch.object(clean, "mounts", return_value={clean.CACHE / "uv/nested"}):
            rows = self.rows()
        for key in ("thumbs", "mesa", "chrome", "go", "uv"):
            with self.subTest(key=key):
                self.assertTrue(rows[key].blocked)
                self.assertFalse(rows[key].enabled)

    def test_empty_uv_git_marker_is_not_a_checkout(self):
        self.file(".cache/uv/sdists-v11/.git", b"")
        self.file(".cache/uv/archive-v0/file")
        self.assertTrue(self.rows()["uv"].enabled)

    def test_keep_current_daemon_and_newest_copilot(self):
        base = ".codex/packages/app-server-daemon/"
        old = self.file(base + "releases/0.9.0-x86/bin/codex")
        current = self.file(base + "releases/0.10.0-x86/bin/codex")
        self.file(base + "releases/0.8.0-arm/bin/codex")
        (self.home / base / "current").symlink_to(current.parents[1])
        copilot = self.file(".cache/copilot/pkg/linux-x64/1.0.9/dist")
        self.file(".cache/copilot/pkg/linux-x64/1.0.10/dist")
        rows = self.rows()
        self.assertEqual(rows["daemon"].paths, (old.parents[1],))
        self.assertEqual(rows["copilot-linux-x64"].paths, (copilot.parent,))

    def test_codex_scratch_scope_and_age(self):
        task = "Documents/Codex/2026-01-01/example/"
        package = self.file(task + "work/packages/download.pkg.tar.zst")
        output = self.file(task + "outputs/result.pkg.tar.zst")
        self.file(task + "work/packages/recent.pkg.tar.zst")
        for p in (package, output):
            os.utime(p, (1, 1))
        self.assertEqual(self.rows()["scratch"].paths, (package,))

    def test_yay_only_untracked_package_archives(self):
        root = ".cache/yay/example/"
        self.file(root + ".git/HEAD")
        self.file(root + "PKGBUILD")
        self.file(root + "tracked.pkg.tar.zst")
        self.file(root + "notes.txt")
        build = self.file(root + "build.pkg.tar.zst")
        self.query.return_value = b"build.pkg.tar.zst\0notes.txt\0"
        self.assertEqual(tuple(clean.yay_files()), (build,))
        self.assertIn("--others", self.query.call_args.args)

    def test_pacman_options_lock_journal_and_crash_age(self):
        old = self.file("packages/demo-1-1-any.pkg.tar.zst")
        new = self.file("packages/demo-2-1-any.pkg.tar.zst")
        dump = self.file("cores/core.old.zst")
        os.utime(dump, (1, 1))
        self.file("cores/core.recent.zst")

        def simulate(*args):
            if args[0].endswith("journalctl"):
                return b"Archived and active journals take up 150.0M in the file system."
            self.assertIn("-d", args)
            paths = [old] if args[-1] == "1" else [old, new]
            return b"Candidates\n" + b"".join(os.fsencode(p) + b"\0" for p in paths)

        self.query.side_effect = simulate
        rows = self.rows()
        self.assertEqual(rows["pac1"].paths, (old,))
        self.assertEqual(rows["pac0"].paths, (old, new))
        self.assertEqual(rows["cores"].paths, (dump,))
        self.assertEqual(rows["journal"].amount, 50 * clean.MIB)
        clean.DBLOCK.touch()
        self.assertFalse(self.rows()["pac0"].enabled)
        self.assertEqual(clean.apply([rows["pac0"]]), 1)
        self.runner.assert_not_called()

    def test_no_cleanup_when_output_is_redirected(self):
        self.file(".cache/thumbnails/photo")
        with patch.object(sys, "argv", ["omarchy-clean"]), patch.object(os, "geteuid", return_value=1000), \
                patch.object(clean, "apply") as apply:
            self.assertEqual(clean.main(), 0)
            apply.assert_not_called()


if __name__ == "__main__":
    unittest.main()
