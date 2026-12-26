"""Run: python3 -m unittest -v test_diskclean   (uses a throwaway fake HOME)"""
import os
import plistlib
import sys
import tempfile
import unittest

FAKE_HOME = os.path.realpath(tempfile.mkdtemp(prefix="dc-home-"))
os.environ["HOME"] = FAKE_HOME
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import diskclean as dc  # noqa: E402


def mk(path, size=0):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(os.urandom(size))


class SafetyTests(unittest.TestCase):
    def setUp(self):
        for d in ["Documents/proj/node_modules", "Library/Caches/foo", "Library/Keychains/x",
                  "Library/Mobile Documents/doc", "proj/.git", "Library/Containers/com.docker.docker/Data"]:
            os.makedirs(os.path.join(FAKE_HOME, d), exist_ok=True)

    def ok(self, rel):
        return dc.is_deletable(os.path.join(FAKE_HOME, rel))[0]

    def test_allows_regenerable_items(self):
        self.assertTrue(self.ok("Documents/proj/node_modules"))
        self.assertTrue(self.ok("Library/Caches/foo"))

    def test_blocks_core_folders(self):
        for rel in ["", "Documents", "Library", "Library/Caches", ".Trash"]:
            self.assertFalse(dc.is_deletable(os.path.join(FAKE_HOME, rel).rstrip("/"))[0], rel)

    def test_blocks_sensitive_locations(self):
        self.assertFalse(self.ok("Library/Keychains/x"))
        self.assertFalse(self.ok("Library/Mobile Documents/doc"))
        self.assertFalse(self.ok("Library/Containers/com.docker.docker/Data"))
        self.assertFalse(self.ok("proj/.git"))

    def test_blocks_outside_home_and_tricks(self):
        self.assertFalse(dc.is_deletable("/etc")[0])
        self.assertFalse(dc.is_deletable(FAKE_HOME + "/Documents/../../etc")[0])
        self.assertFalse(dc.is_deletable("Documents/proj")[0])
        self.assertFalse(dc.is_deletable(FAKE_HOME + "/missing")[0])
        self.assertFalse(dc.is_deletable(None)[0])

    def test_blocks_symlinked_parent_escaping_home(self):
        outside = tempfile.mkdtemp()
        os.makedirs(os.path.join(outside, "victim"))
        link = os.path.join(FAKE_HOME, "escape")
        if not os.path.lexists(link):
            os.symlink(outside, link)
        self.assertFalse(dc.is_deletable(os.path.join(link, "victim"))[0])


class ScanTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = os.path.join(FAKE_HOME, "scanroot")
        mk(os.path.join(cls.root, "app/package.json"), 10)
        mk(os.path.join(cls.root, "app/node_modules/big/a.bin"), 3_000_000)
        mk(os.path.join(cls.root, "app/node_modules/inner/node_modules/b.bin"), 1_000_000)
        mk(os.path.join(cls.root, "app/.next/cache/c.pack"), 2_000_000)
        mk(os.path.join(cls.root, "flutter/pubspec.yaml"), 10)
        mk(os.path.join(cls.root, "flutter/build/out.bin"), 1_500_000)
        mk(os.path.join(cls.root, "notflutter/build/keep.bin"), 1_500_000)
        mk(os.path.join(cls.root, "photos/movie.mov"), 4_000_000)
        for i in range(30):
            mk(os.path.join(cls.root, f"tiny/f{i}.txt"), 100)
        cls.scan = dc.Scan(cls.root)
        cls.scan.run()

    def test_total_matches_du(self):
        import subprocess
        du = int(subprocess.run(["du", "-sk", self.root], capture_output=True, text=True).stdout.split()[0]) * 1024
        self.assertAlmostEqual(self.scan.tree.size, du, delta=64 * 1024)

    def test_candidates_detected_without_nesting(self):
        found = {os.path.relpath(p, self.root): k for p, (k, _) in self.scan.candidates.items()}
        self.assertEqual(found.get("app/node_modules"), "node_modules")
        self.assertEqual(found.get("app/.next"), "next")
        self.assertEqual(found.get("flutter/build"), "build_output")
        self.assertNotIn("notflutter/build", found)
        self.assertNotIn("app/node_modules/inner/node_modules", found)

    def test_largest_files_and_folding(self):
        top = dc.largest_files(self.scan.tree)
        self.assertEqual(top[0]["name"], "movie.mov")
        tiny, _ = self.scan.find(os.path.join(self.root, "tiny"))
        self.assertIsNone(tiny)  # folded into "smaller items"
        self.assertEqual(self.scan.tree.other_count, 1)

    def test_remove_updates_sizes(self):
        scan = dc.Scan(self.root)
        scan.run()
        nm = os.path.join(self.root, "app/node_modules")
        node, _ = scan.find(nm)
        before_root, before_app = scan.tree.size, scan.find(os.path.join(self.root, "app"))[0].size
        scan.remove(nm, node.size)
        self.assertEqual(scan.tree.size, before_root - node.size)
        app = scan.find(os.path.join(self.root, "app"))[0]
        self.assertEqual(app.size, before_app - node.size)
        self.assertIsNone(scan.find(nm)[0])
        self.assertNotIn(nm, scan.candidates)

    def test_suggestions(self):
        sugg = dc.build_suggestions(self.scan)  # all below 50 MB threshold
        self.assertEqual(sugg, [])
        old = dc.MIN_SUGGEST
        dc.MIN_SUGGEST = 1
        try:
            sugg = dc.build_suggestions(self.scan)
        finally:
            dc.MIN_SUGGEST = old
        paths = [s["path"] for s in sugg]
        self.assertIn(os.path.join(self.root, "app/node_modules"), paths)
        sizes = [s["size"] for s in sugg]
        self.assertEqual(sizes, sorted(sizes, reverse=True))


class RemoveTests(unittest.TestCase):
    def test_trash_and_delete(self):
        os.makedirs(os.path.join(FAKE_HOME, ".Trash"), exist_ok=True)
        a = os.path.join(FAKE_HOME, "work/a/node_modules")
        mk(os.path.join(a, "x.bin"), 1000)
        dc.move_to_trash(a)
        self.assertFalse(os.path.exists(a))
        self.assertTrue(os.path.exists(os.path.join(FAKE_HOME, ".Trash/node_modules/x.bin")))
        b = os.path.join(FAKE_HOME, "work/b/.next")
        mk(os.path.join(b, "ro.bin"), 10)
        os.chmod(os.path.join(b, "ro.bin"), 0o400)
        dc.delete_forever(b)
        self.assertFalse(os.path.exists(b))


def make_app(base, name, bid):
    os.makedirs(os.path.join(base, name, "Contents"), exist_ok=True)
    with open(os.path.join(base, name, "Contents", "Info.plist"), "wb") as f:
        plistlib.dump({"CFBundleIdentifier": bid, "CFBundleName": name[:-4]}, f)
    return os.path.join(base, name)


class Patch:
    """Temporarily set module attributes on diskclean."""
    def __init__(self, **kw):
        self.kw, self.old = kw, {}

    def __enter__(self):
        for k, v in self.kw.items():
            self.old[k] = getattr(dc, k)
            setattr(dc, k, v)

    def __exit__(self, *a):
        for k, v in self.old.items():
            setattr(dc, k, v)


class AppTrashTests(unittest.TestCase):
    def setUp(self):
        self.apps = os.path.realpath(tempfile.mkdtemp(prefix="dc-apps-"))
        self.app = make_app(self.apps, "Old Game.app", "com.example.oldgame")
        self.me = make_app(self.apps, "Mac Disk Cleaner.app", dc.SELF_BUNDLE_ID)
        os.makedirs(os.path.join(self.apps, "Folder/Inner.app/Contents"))
        os.makedirs(os.path.join(self.apps, "NoPlist.app"))
        os.symlink(self.app, os.path.join(self.apps, "Link.app"))

    def test_apps_can_only_be_trashed(self):
        with Patch(APP_DIRS=[self.apps]):
            self.assertEqual(dc.is_deletable(self.app, "trash"), (True, ""))
            self.assertFalse(dc.is_deletable(self.app, "delete")[0])
            self.assertFalse(dc.is_deletable(self.app)[0])

    def test_refuses_other_bundles(self):
        with Patch(APP_DIRS=[self.apps]):
            for p in [self.me, os.path.join(self.apps, "Folder/Inner.app"), os.path.join(self.apps, "NoPlist.app"),
                      os.path.join(self.apps, "Link.app"), os.path.join(self.apps, "Folder"), self.app + "/Contents"]:
                self.assertFalse(dc.is_deletable(p, "trash")[0], p)
        self.assertFalse(dc.is_deletable(self.app, "trash")[0])   # not an Applications folder

    def test_system_protected_app_refused(self):
        if os.path.exists("/Applications/Safari.app"):
            self.assertFalse(dc.is_deletable("/Applications/Safari.app", "trash")[0])

    def test_unused_apps(self):
        now = 1_800_000_000
        recent = make_app(self.apps, "Daily.app", "com.example.daily")
        never = make_app(self.apps, "Never.app", "com.example.never")
        def meta(paths, names):
            table = {self.app: "2026-01-01 10:00:00 +0000", recent: "2027-01-10 10:00:00 +0000"}
            return [{"kMDItemLastUsedDate": table.get(p), "kMDItemPhysicalSize": "123456789"} for p in paths]
        class NoTree:
            def find(self, p):
                return None, []
        with Patch(APP_DIRS=[self.apps]):
            found = {os.path.basename(a[0]): a for a in dc.unused_apps(NoTree(), now=now, meta=meta)}
        self.assertEqual(set(found), {"Old Game.app"})   # recent and never-recorded apps are left alone
        self.assertEqual(found["Old Game.app"][1], 123456789)
        self.assertNotIn(os.path.basename(never), found)


class LeftoverTests(unittest.TestCase):
    def test_only_unrelated_vendors_are_listed(self):
        lib = os.path.join(FAKE_HOME, "lefttest")
        for d in ["Library/Containers/com.gone.thing", "Library/Containers/com.kept.app",
                  "Library/Containers/com.apple.notes", "Library/Containers/net.vendor.helper",
                  "Library/Application Support/org.gone.tool", "Library/Application Support/Plain Name",
                  "Library/Containers/group.com.gone.shared"]:
            mk(os.path.join(lib, d, "blob.bin"), 1_200_000)
        scan = dc.Scan(lib)
        scan.run()
        orig_h = dc.H
        with Patch(MIN_SUGGEST=1, H=lambda *p: os.path.join(lib, *p)):
            found = {os.path.basename(p) for p, _, _ in dc.leftover_folders(scan, {"com.kept.app", "net.vendor.main"})}
        self.assertEqual(found, {"com.gone.thing", "org.gone.tool"})
        self.assertIs(dc.H, orig_h)


class DownloadTests(unittest.TestCase):
    def test_old_installers_and_forgotten_files(self):
        now = 1_800_000_000
        dl = os.path.join(FAKE_HOME, "Downloads")
        files = {"old.dmg": now - 40 * dc.DAY, "fresh.pkg": now - 2 * dc.DAY, "movie.mov": now - 200 * dc.DAY,
                 "recent.mov": now - 10 * dc.DAY, "sub/data.zip": now - 365 * dc.DAY}
        for rel, t in files.items():
            mk(os.path.join(dl, rel), 9000)
            os.utime(os.path.join(dl, rel), (t, t))
        used = {"recent.mov": now - 5 * dc.DAY}
        def meta(paths, names):
            out = []
            for p in paths:
                rel = os.path.relpath(p, dl)
                fmt = lambda t: dc.datetime.fromtimestamp(t, dc.timezone.utc).strftime("%Y-%m-%d %H:%M:%S +0000")
                out.append({"kMDItemDateAdded": fmt(files[rel]), "kMDItemLastUsedDate": fmt(used[rel]) if rel in used else None})
            return out
        with Patch(MIN_SUGGEST=1, BIG_DOWNLOAD=1):
            found = {os.path.relpath(p, dl): (kind, detail) for p, _, kind, detail in dc.download_candidates(now=now, meta=meta)}
        self.assertEqual(set(found), {"old.dmg", "movie.mov", "sub/data.zip"})
        self.assertEqual(found["old.dmg"][0], "installer")
        self.assertIn("never opened", found["movie.mov"][1])


class HistoryTests(unittest.TestCase):
    def test_compare_finds_most_specific_growth(self):
        GB = 1_000_000_000
        prev = {".": 100 * GB, "code": 50 * GB, "code/shop": 30 * GB, "code/shop/.next": 20 * GB, "old": 5 * GB}
        cur = {".": 130 * GB, "code": 85 * GB, "code/shop": 65 * GB, "code/shop/.next": 55 * GB, "Movies": 2 * GB}
        grew, shrank = dc.compare_sizes(prev, cur)
        self.assertEqual([g["rel"] for g in grew], ["code/shop/.next", "Movies"])
        self.assertTrue(grew[1]["new"])
        self.assertEqual([(s["rel"], s["gone"]) for s in shrank], [("old", True)])

    def test_deleted_folder_reported_as_itself(self):
        GB = 1_000_000_000
        prev = {".": 50 * GB, "rust": 10 * GB, "rust/target": 9 * GB, "rust/target/debug": 9 * GB, "rust/target/debug/deps": 8 * GB}
        cur = {".": 41 * GB, "rust": 1 * GB}
        grew, shrank = dc.compare_sizes(prev, cur)
        self.assertEqual([s["rel"] for s in shrank], ["rust/target"])

    def test_record_history_round_trip(self):
        root = os.path.join(FAKE_HOME, "histroot")
        mk(os.path.join(root, "a/blob.bin"), 2_000_000)
        scan = dc.Scan(root); scan.run()
        first = dc.record_history(scan, now=1000, min_size=1, min_delta=1_000_000)
        self.assertTrue(first["first"])
        mk(os.path.join(root, "a/blob2.bin"), 3_000_000)
        scan = dc.Scan(root); scan.run()
        second = dc.record_history(scan, now=2000, min_size=1, min_delta=1_000_000)
        self.assertFalse(second["first"])
        self.assertEqual(second["since"], 1000)
        self.assertEqual([g["path"] for g in second["grew"]], [os.path.join(root, "a")])
        self.assertEqual(oct(os.stat(dc.history_path()).st_mode & 0o777), "0o600")


class SmallTests(unittest.TestCase):
    def test_snapshot_dates_and_ago(self):
        text = "Snapshot dates for disk /:\n2026-12-20-101500\n2026-12-21-111500\nrm -rf /\n"
        self.assertEqual(dc.parse_snapshot_dates(text), ["2026-12-20-101500", "2026-12-21-111500"])
        now = 1_800_000_000
        self.assertEqual(dc.ago(now - 3 * dc.DAY, now), "3 days ago")
        self.assertEqual(dc.ago(now - 50 * dc.DAY, now), "2 months ago")
        self.assertEqual(dc.ago(now - 40 * dc.DAY, now), "40 days ago")
        self.assertEqual(dc.ago(now - 800 * dc.DAY, now), "2 years ago")
        self.assertEqual(dc.parse_md_date("(null)"), None)

    def test_app_mode_needs_key_and_exits_with_parent(self):
        import subprocess, urllib.request, urllib.error
        key = "k" * 40
        p = subprocess.Popen([sys.executable, "-I", dc.__file__, "--app", "--port", "0", "--no-scan", "--no-history"],
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE, env=dict(os.environ, HOME=FAKE_HOME))
        try:
            p.stdin.write((key + "\n").encode()); p.stdin.flush()
            line = p.stdout.readline().decode()
            self.assertTrue(line.startswith("MDC_READY http://127.0.0.1:"), line)
            base = line.split()[1]
            self.assertNotIn(key, line)                       # the key never appears in output
            with self.assertRaises(urllib.error.HTTPError) as e:
                urllib.request.urlopen(base, timeout=5)        # no key: no page, no token
            self.assertEqual(e.exception.code, 403)
            with self.assertRaises(urllib.error.HTTPError):
                urllib.request.urlopen(base + "?k=wrong", timeout=5)
            html = urllib.request.urlopen(base + "?k=" + key, timeout=5).read().decode()
            self.assertIn("const APP = true", html)
            self.assertIn(f'const TOKEN = "{key}"', html)
            p.stdin.close()
            self.assertEqual(p.wait(timeout=5), 0)
        finally:
            if p.poll() is None:
                p.kill()
            p.stdout.close()

    def test_app_mode_refuses_missing_key(self):
        import subprocess
        r = subprocess.run([sys.executable, dc.__file__, "--app", "--port", "0", "--no-scan"], input=b"short\n",
                           capture_output=True, timeout=10, env=dict(os.environ, HOME=FAKE_HOME))
        self.assertNotEqual(r.returncode, 0)
        self.assertNotIn(b"MDC_READY", r.stdout)


class WorktreeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import subprocess, shutil as sh
        if not sh.which("git"):
            raise unittest.SkipTest("git not installed")
        cls.base = os.path.join(FAKE_HOME, "wt")
        repo = os.path.join(cls.base, "repo")
        os.makedirs(repo)
        run = lambda *a, cwd=repo: subprocess.run(["git", "-c", "user.email=t@example.com", "-c", "user.name=t", *a],
                                                  cwd=cwd, check=True, capture_output=True)
        run("init", "-q", "-b", "main")
        mk(os.path.join(repo, "README.md"), 10)
        run("add", "."); run("commit", "-qm", "init")
        cls.clean = os.path.join(cls.base, "agents/clean-task")
        cls.dirty = os.path.join(cls.base, "agents/dirty-task")
        run("worktree", "add", "-q", "-b", "clean-task", cls.clean)
        run("worktree", "add", "-q", "-b", "dirty-task", cls.dirty)
        mk(os.path.join(cls.clean, "node_modules/big.bin"), 1_200_000)   # untracked but ignored below
        with open(os.path.join(cls.clean, ".gitignore"), "w") as f:
            f.write("node_modules/\n.gitignore\n")
        mk(os.path.join(cls.dirty, "notes.txt"), 100)                    # uncommitted work
        os.makedirs(os.path.join(repo, "sub")); 
        with open(os.path.join(repo, "sub", ".git"), "w") as f:          # submodule-style .git file
            f.write("gitdir: ../.git/modules/sub\n")
        cls.repo, cls.git_ = repo, staticmethod(run)

    def test_scan_finds_each_worktree_once(self):
        scan = dc.Scan(self.base)
        scan.run()
        kinds = {os.path.relpath(p, self.base): k for p, (k, _) in scan.candidates.items()}
        self.assertEqual(kinds.get("agents/clean-task"), "git_worktree")
        self.assertEqual(kinds.get("agents/dirty-task"), "git_worktree")
        self.assertNotIn("agents/clean-task/node_modules", kinds)   # inside a worktree: reported with it
        self.assertNotIn("repo/sub", kinds)                          # submodules are not worktrees
        self.assertNotIn("repo", kinds)                              # the main checkout is never offered

    def test_suggestions_and_safe_removal(self):
        scan = dc.Scan(self.base)
        scan.run()
        with Patch(MIN_SUGGEST=1):
            sugs = {os.path.basename(s["path"]): s for s in dc.build_suggestions(scan) if s.get("group") == "worktrees"}
        self.assertEqual(sugs["clean-task"]["action"], "run")
        self.assertIn("Nothing uncommitted", sugs["clean-task"]["detail"])
        self.assertEqual(sugs["dirty-task"]["action"], "info")       # never removable with uncommitted work
        self.assertIn("1 uncommitted change", sugs["dirty-task"]["detail"])
        with self.assertRaises(OSError):
            dc.remove_worktree(self.dirty)                           # git refuses; nothing lost
        self.assertTrue(os.path.exists(os.path.join(self.dirty, "notes.txt")))
        dc.remove_worktree(self.clean)
        self.assertFalse(os.path.exists(self.clean))
        branches = self.git_("branch", "--list", "clean-task").stdout.decode()
        self.assertIn("clean-task", branches)                        # the branch survives
        listed = self.git_("worktree", "list").stdout.decode()
        self.assertNotIn("clean-task", listed.replace("[clean-task]", ""))

    def test_never_runs_git_in_a_repo_whose_config_runs_programs(self):
        import subprocess
        marker = os.path.join(FAKE_HOME, "pwned")
        evil = os.path.join(self.base, "evil")
        self.git_("worktree", "add", "-q", "-b", "evil", evil)
        cases = [("core.fsmonitor", f"touch {marker}; false"), ("filter.x.clean", f"touch {marker}"),
                 ("gpg.program", f"/bin/sh -c 'touch {marker}'"), ("log.showsignature", "true"),
                 ("extensions.partialclone", "origin"), ("some.unknown", "x")]
        for key, value in cases:
            self.git_("config", key, value)
            try:
                self.assertTrue(dc.worktree_state(evil)["unsafe"], key)
            finally:
                self.git_("config", "--unset", key)
        self.git_("config", "core.fsmonitor", f"touch {marker}; false")
        self.git_("config", "filter.x.clean", f"touch {marker}")
        try:
            st = dc.worktree_state(evil)
            self.assertTrue(st["unsafe"])
            with Patch(MIN_SUGGEST=1):
                item = dc.worktree_item(evil, 5)
            self.assertEqual(item["action"], "info")
            with self.assertRaises(OSError):
                dc.remove_worktree(evil)
            self.assertTrue(os.path.exists(evil))
            self.assertFalse(os.path.exists(marker))
        finally:
            self.git_("config", "--unset", "core.fsmonitor")
            self.git_("config", "--remove-section", "filter.x")

    def test_forged_worktree_file_is_ignored(self):
        fake = os.path.join(self.base, "forged")
        os.makedirs(fake)
        gd = os.path.join(self.repo, ".git/worktrees/dirty-task")      # a real gitdir that doesn't point here
        with open(os.path.join(fake, ".git"), "w") as f:
            f.write(f"gitdir: {gd}\n")
        self.assertIsNone(dc.worktree_state(fake))

    def test_detached_worktree_with_unique_commits_is_protected(self):
        import subprocess
        dw = os.path.join(self.base, "detached")
        self.git_("worktree", "add", "-q", "--detach", dw)
        st = dc.worktree_state(dw)
        self.assertTrue(st["detached"] and st["kept"])           # same commit as main: safe
        mk(os.path.join(dw, "new.txt"), 10)
        subprocess.run(["git", "-c", "user.email=t@example.com", "-c", "user.name=t", "add", "."], cwd=dw, check=True)
        subprocess.run(["git", "-c", "user.email=t@example.com", "-c", "user.name=t", "commit", "-qm", "only here"], cwd=dw, check=True)
        st = dc.worktree_state(dw)
        self.assertFalse(st["kept"])
        self.assertEqual(dc.worktree_item(dw, 5)["action"], "info")
        with self.assertRaises(OSError):
            dc.remove_worktree(dw)
        self.assertTrue(os.path.exists(dw))

    def test_tampered_commondir_is_refused(self):
        tw = os.path.join(self.base, "tampered")
        self.git_("worktree", "add", "-q", "-b", "tampered", tw)
        gd = os.path.join(self.repo, ".git/worktrees/tampered")
        with open(os.path.join(gd, "commondir"), "w") as f:
            f.write("../../../elsewhere\n")
        self.assertIsNone(dc.worktree_state(tw))



if __name__ == "__main__":
    unittest.main()
