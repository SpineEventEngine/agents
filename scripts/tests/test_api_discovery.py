"""Tests for how the `api-discovery` scripts find the workspace root.

The scripts look for sibling clones and the extraction cache under the
workspace root: by default, the parent of the consumer repository. A Claude
Code desktop session works in a linked worktree at
`<repo>/.claude/worktrees/<name>`, whose own parent is not the workspace; the
scripts must look next to the main checkout instead.

The tests build a throwaway workspace with a consumer repository, a sibling
clone, and a populated extraction cache, then run `discover` as a consumer
would: from its copy under `.agents/scripts/api-discovery/`. The workspace
also holds a `summit`-like superproject: its repositories are submodules,
each with its own `config` and `.agents/shared` submodules, and a session
may work in a worktree of one of them, or in a worktree of the superproject,
which keeps its own submodules as siblings but shares the main checkout's
cache.

They need `bash` and `git`. From the repository root:

    python3 -m unittest discover -s scripts/tests
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


REPO = Path(__file__).resolve().parents[2]
SCRIPTS = REPO / "scripts" / "api-discovery"
REQUIRED_TOOLS = ("bash", "git")
SCRIPTS_IN_CONSUMER = Path(".agents") / "scripts" / "api-discovery"
CACHE = Path(".agents") / "caches" / "api-discovery" / "sources"

SPINE_ARTIFACT = "io.spine:spine-base"
SPINE_ARTIFACT_DECLARED = SPINE_ARTIFACT + ":2.0.0"
OTHER_ARTIFACT = "com.example:lib:1.0"

DEP_FILE = """\
// https://github.com/SpineEventEngine/base-libraries
object Base {
    const val version = "2.0.0"
    const val lib = "io.spine:spine-base:$version"
}
"""

FX: Fixture | None = None


def setUpModule() -> None:
    global FX
    missing = [tool for tool in REQUIRED_TOOLS if shutil.which(tool) is None]
    if missing:
        raise unittest.SkipTest("requires " + ", ".join(missing))
    FX = Fixture(Path(tempfile.mkdtemp(prefix="api-discovery-tests-")).resolve())


def tearDownModule() -> None:
    if FX is not None:
        shutil.rmtree(FX.base, ignore_errors=True)


class Fixture:
    """A workspace the tests share; a test that changes it restores it."""

    def __init__(self, base: Path) -> None:
        self.base = base
        home = base / "home"
        home.mkdir()
        self.env = isolated_env(home)

        self.ws = base / "ws"
        self.sibling = self.ws / "base-libraries" / "base"
        (self.sibling / "src" / "main").mkdir(parents=True)
        self.cached = self.cache_entry(self.ws)

        self.clone = self.new_repo(self.ws / "consumer")
        self.add_consumer(self.clone)
        self.worktree = self.add_worktree(self.clone)

        # A consumer that is not the top of its Git repository.
        self.mono = self.new_repo(self.ws / "mono")
        self.add_consumer(self.mono / "consumer")
        self.mono_sibling = self.mono / "base-libraries" / "base"
        (self.mono_sibling / "src" / "main").mkdir(parents=True)
        self.mono_worktree = self.add_worktree(self.mono)
        # A consumer that only the worktree's branch adds.
        self.add_consumer(self.mono_worktree / "new-consumer")

        # A bare main repository has no main working tree to stand beside.
        self.bare = self.ws / "bare" / "consumer.git"
        self.git(self.ws, "clone", "-q", "--bare", str(self.clone), str(self.bare))
        self.bare_worktree = self.ws / "bare-wt"
        self.git(self.bare, "worktree", "add", "-q", str(self.bare_worktree), "master")
        # A bare repository kept as `<repo>/.git`, with its worktrees in `<repo>/`.
        bare_dot_git = self.ws / "tool" / ".git"
        self.git(self.ws, "clone", "-q", "--bare", str(self.clone), str(bare_dot_git))
        self.bare_dot_git_worktree = self.ws / "tool" / "feature"
        self.git(bare_dot_git, "worktree", "add", "-q", str(self.bare_dot_git_worktree), "master")

        # Like `summit`: the repositories are submodules of a superproject,
        # and each has its own `config` and `.agents/shared` submodules.
        agents = self.new_repo(base / "src" / "agents")
        shutil.copytree(SCRIPTS, agents / "scripts" / "api-discovery",
                        ignore=shutil.ignore_patterns(".workspace-root"))
        self.commit_all(agents)
        config = self.new_repo(base / "src" / "config")
        write_file(config / "README.md", "config\n")
        self.commit_all(config)
        tool_base = self.new_repo(base / "src" / "tool-base")
        self.add_consumer(tool_base, agents=agents, config=config)
        base_libraries = self.new_repo(base / "src" / "base-libraries")
        write_file(base_libraries / "base" / "src" / "main" / "Base.java", "class Base {}\n")
        self.commit_all(base_libraries)
        self.summit = self.new_repo(base / "summit")
        for repo in (tool_base, base_libraries):
            self.git(self.summit, "submodule", "add", "-q", str(repo), repo.name)
        self.git(self.summit, "submodule", "update", "-q", "--init", "--recursive")
        self.commit_all(self.summit)
        self.summit_sibling = self.summit / "base-libraries" / "base"
        self.summit_cached = self.cache_entry(self.summit)
        # A desktop session on `summit/tool-base`.
        self.submodule_worktree = self.add_worktree(self.summit / "tool-base")
        self.git(self.submodule_worktree, "submodule", "update", "-q", "--init")
        self.summit_cached_spine = self.cache_entry(self.summit, SPINE_ARTIFACT_DECLARED)
        # A desktop session on `summit` itself, with only `tool-base` checked
        # out: `base-libraries` stays an empty directory.
        self.summit_worktree = self.add_worktree(self.summit)
        self.git(self.summit_worktree, "submodule", "update", "-q", "--init", "--recursive",
                 "--", "tool-base")
        # Another, with every submodule checked out.
        self.summit_worktree_full = self.add_worktree(self.summit, "full")
        self.git(self.summit_worktree_full, "submodule", "update", "-q", "--init", "--recursive")

        self.bin = base / "bin"
        self.bin.mkdir()

    def git(self, cwd: Path, *args: str) -> str:
        result = subprocess.run(["git", *args], cwd=cwd, env=self.env,
                                capture_output=True, text=True, check=False)
        if result.returncode != 0:
            raise RuntimeError(f"git {' '.join(args)} in {cwd}: {result.stderr.strip()}")
        return result.stdout.strip()

    def new_repo(self, path: Path) -> Path:
        path.mkdir(parents=True)
        self.git(path, "init", "-q", "-b", "master")
        return path

    def commit_all(self, repo: Path) -> None:
        self.git(repo, "add", "-A")
        self.git(repo, "commit", "-q", "-m", repo.name)

    def add_consumer(self, path: Path, *, agents: Path | None = None,
                     config: Path | None = None) -> None:
        """Commits a consumer repository's files at `path`.

        Given the `agents` repository, the scripts come from its `.agents/shared`
        submodule, as in a real consumer; otherwise, they are a plain copy.
        """
        dependency = path / "buildSrc" / "src" / "main" / "kotlin" / "io" / "spine" / "dependency"
        write_file(dependency / "local" / "Base.kt", DEP_FILE)
        if config is not None:
            self.git(path, "submodule", "add", "-q", str(config), "config")
        if agents is None:
            shutil.copytree(SCRIPTS, path / SCRIPTS_IN_CONSUMER,
                            ignore=shutil.ignore_patterns(".workspace-root"))
        else:
            self.git(path, "submodule", "add", "-q", str(agents), ".agents/shared")
            (path / ".agents" / "scripts").symlink_to("shared/scripts")
        self.commit_all(path)

    def add_worktree(self, repo: Path, name: str = "wt") -> Path:
        """Adds a worktree where the desktop app puts a session's worktree."""
        worktree = repo / ".claude" / "worktrees" / name
        self.git(repo, "worktree", "add", "-q", "-b", name, str(worktree))
        return worktree

    @staticmethod
    def cache_entry(root: Path, coordinate: str = OTHER_ARTIFACT) -> Path:
        group, artifact, version = coordinate.split(":")
        entry = root / CACHE / group / artifact / version
        write_file(entry / "Lib.java", "class Lib {}\n")
        return entry

    def fake_git(self, body: str) -> dict[str, str]:
        """Returns an environment whose `git` is a script with the given body."""
        write_script(self.bin / "git", body)
        return {"PATH": f"{self.bin}{os.pathsep}{self.env['PATH']}"}


def isolated_env(home: Path) -> dict[str, str]:
    env = {key: value for key, value in os.environ.items()
           if key not in ("CLAUDE_PROJECT_DIR", "CDPATH", "SPINE_API_DISCOVERY_DIR")
           and not key.startswith("GIT_")}
    env.update({
        # No `~/.gradle` cache: every non-Spine artifact must come from the
        # extraction cache.
        "HOME": str(home),
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_AUTHOR_NAME": "API Discovery Tests",
        "GIT_AUTHOR_EMAIL": "api-discovery-tests@example.com",
        "GIT_COMMITTER_NAME": "API Discovery Tests",
        "GIT_COMMITTER_EMAIL": "api-discovery-tests@example.com",
        # The submodules are cloned from local paths.
        "GIT_CONFIG_COUNT": "1",
        "GIT_CONFIG_KEY_0": "protocol.file.allow",
        "GIT_CONFIG_VALUE_0": "always",
    })
    return env


def write_file(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def write_script(path: Path, body: str) -> None:
    write_file(path, "#!/usr/bin/env bash\n" + body)
    path.chmod(0o755)


class DiscoverTest(unittest.TestCase):

    def discover(self, checkout: Path, query: str,
                 env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
        return subprocess.run([str(checkout / SCRIPTS_IN_CONSUMER / "discover"), query],
                              cwd=checkout, env={**FX.env, **(env or {})},
                              capture_output=True, text=True, check=False)

    def assertResolves(self, result: subprocess.CompletedProcess[str], path: Path) -> None:
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual(str(path), result.stdout.strip(), result.stderr)

    def test_clone_finds_sibling_beside_it(self) -> None:
        self.assertResolves(self.discover(FX.clone, SPINE_ARTIFACT), FX.sibling)

    def test_clone_finds_cache_beside_it(self) -> None:
        self.assertResolves(self.discover(FX.clone, OTHER_ARTIFACT), FX.cached)

    def test_worktree_finds_sibling_beside_main_checkout(self) -> None:
        self.assertResolves(self.discover(FX.worktree, SPINE_ARTIFACT), FX.sibling)

    def test_worktree_finds_cache_beside_main_checkout(self) -> None:
        self.assertResolves(self.discover(FX.worktree, OTHER_ARTIFACT), FX.cached)

    def test_nested_consumer_in_worktree_resolves_as_in_main_checkout(self) -> None:
        self.assertResolves(self.discover(FX.mono / "consumer", SPINE_ARTIFACT),
                            FX.mono_sibling)
        self.assertResolves(self.discover(FX.mono_worktree / "consumer", SPINE_ARTIFACT),
                            FX.mono_sibling)

    def test_worktree_only_nested_consumer_finds_sibling_in_main_checkout(self) -> None:
        self.assertFalse((FX.mono / "new-consumer").exists())
        self.assertResolves(self.discover(FX.mono_worktree / "new-consumer", SPINE_ARTIFACT),
                            FX.mono_sibling)

    def test_submodule_finds_sibling_in_superproject(self) -> None:
        self.assertResolves(self.discover(FX.summit / "tool-base", SPINE_ARTIFACT),
                            FX.summit_sibling)

    def test_submodule_finds_cache_in_superproject(self) -> None:
        self.assertResolves(self.discover(FX.summit / "tool-base", OTHER_ARTIFACT),
                            FX.summit_cached)

    def test_submodule_worktree_finds_sibling_beside_main_checkout(self) -> None:
        self.assertResolves(self.discover(FX.submodule_worktree, SPINE_ARTIFACT),
                            FX.summit_sibling)

    def test_submodule_worktree_finds_cache_beside_main_checkout(self) -> None:
        self.assertResolves(self.discover(FX.submodule_worktree, OTHER_ARTIFACT),
                            FX.summit_cached)

    def test_superproject_worktree_keeps_its_own_siblings(self) -> None:
        self.assertResolves(self.discover(FX.summit_worktree_full / "tool-base", SPINE_ARTIFACT),
                            FX.summit_worktree_full / "base-libraries" / "base")

    def test_superproject_worktree_shares_cache_of_main_checkout(self) -> None:
        self.assertResolves(self.discover(FX.summit_worktree_full / "tool-base", OTHER_ARTIFACT),
                            FX.summit_cached)

    def test_pointer_to_superproject_worktree_is_taken_as_given_for_cache(self) -> None:
        # Unlike the default, a pointer is never moved to the main checkout.
        root = FX.summit_worktree_full
        cached = FX.cache_entry(root)
        self.addCleanup(shutil.rmtree, root / ".agents")
        checkout = root / "tool-base"
        pointer = checkout / SCRIPTS_IN_CONSUMER / ".workspace-root"
        write_file(pointer, f"{root}\n")
        self.addCleanup(pointer.unlink)
        self.assertResolves(self.discover(checkout, OTHER_ARTIFACT), cached)

    def test_uninitialized_sibling_falls_back_to_cache(self) -> None:
        self.assertFallsBackFromUninitializedSibling()

    def test_uninitialized_sibling_with_hidden_files_falls_back_to_cache(self) -> None:
        # Finder leaves a `.DS_Store` in a directory it opens.
        clutter = FX.summit_worktree / "base-libraries" / ".DS_Store"
        write_file(clutter, "")
        self.addCleanup(clutter.unlink)
        self.assertFallsBackFromUninitializedSibling()

    def assertFallsBackFromUninitializedSibling(self) -> None:
        result = self.discover(FX.summit_worktree / "tool-base", SPINE_ARTIFACT)
        self.assertResolves(result, FX.summit_cached_spine)
        sibling = FX.summit_worktree / "base-libraries"
        self.assertIn(f"sibling not checked out: {sibling} has no visible files", result.stderr)

    def test_pointer_takes_precedence_in_worktree(self) -> None:
        alt = FX.base / "alt"
        cached = FX.cache_entry(alt)
        pointer = FX.worktree / SCRIPTS_IN_CONSUMER / ".workspace-root"
        write_file(pointer, f"{alt}\n")
        self.addCleanup(pointer.unlink)
        self.assertResolves(self.discover(FX.worktree, OTHER_ARTIFACT), cached)

    def test_worktree_of_bare_repository_keeps_its_parent(self) -> None:
        # No main working tree: the parent of the worktree is the workspace.
        self.assertResolves(self.discover(FX.bare_worktree, SPINE_ARTIFACT), FX.sibling)

    def test_worktree_of_bare_dot_git_finds_sibling_beside_its_folder(self) -> None:
        # `ws/tool/.git` makes `ws/tool` the repository's folder, as for a clone.
        self.assertResolves(self.discover(FX.bare_dot_git_worktree, SPINE_ARTIFACT),
                            FX.sibling)

    def test_clone_keeps_path_through_symlink(self) -> None:
        # Git resolves symlinks; a clone keeps the path it was entered by.
        link = FX.base / "link"
        link.symlink_to(FX.ws)
        self.addCleanup(link.unlink)
        clone = link / FX.clone.name
        self.assertResolves(self.discover(clone, SPINE_ARTIFACT, {"PWD": str(clone)}),
                            link / FX.sibling.relative_to(FX.ws))

    def test_clone_without_git(self) -> None:
        env = FX.fake_git("exit 127\n")
        self.assertResolves(self.discover(FX.clone, SPINE_ARTIFACT, env), FX.sibling)

    def test_worktree_keeps_its_parent_with_git_before_2_31(self) -> None:
        # Git before 2.31 does not know `--path-format` and echoes it back.
        real_git = shutil.which("git", path=FX.env["PATH"])
        env = FX.fake_git(
            'args=()\n'
            'for arg in "$@"; do\n'
            '    if [ "$arg" = --path-format=absolute ]; then echo "$arg"; '
            'else args+=("$arg"); fi\n'
            'done\n'
            f'exec "{real_git}" "${{args[@]}}"\n'
        )
        result = self.discover(FX.worktree, SPINE_ARTIFACT, env)
        # As before the fix: the parent of the worktree holds no sibling and no cache.
        self.assertEqual(10, result.returncode, result.stderr)
        self.assertIn(f"sibling not on disk: {FX.worktree.parent}/base-libraries",
                      result.stderr)


if __name__ == "__main__":
    unittest.main()
