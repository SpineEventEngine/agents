from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "update_copyright.py"

# Headers matching the test profile: stale files WOULD be re-stamped unless
# excluded, so an unchanged stale file proves exclusion, not a no-op.
STALE_BLOCK = (
    "/*\n"
    " * Copyright 2024 ACME\n"
    " * All rights reserved\n"
    " */\n"
    "\n"
)
FRESH_BLOCK = STALE_BLOCK.replace("2024", "2026")
STALE_HASH = "# Copyright 2024 ACME\n# All rights reserved\n\n"
FRESH_HASH = STALE_HASH.replace("2024", "2026")


class UpdateCopyrightTest(unittest.TestCase):
    def test_default_run_leaves_plain_source_without_header_unchanged(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            self.write_profile(root)
            source = root / "Foo.java"
            original = "class Foo {}\n"
            source.write_text(original, encoding="utf-8")

            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            subprocess.run(["git", "add", "Foo.java"], cwd=root, check=True)

            result = self.run_script(root)

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Updated 0 file(s).", result.stdout)
            self.assertEqual(result.stderr, "")
            self.assertEqual(source.read_text(encoding="utf-8"), original)

    def test_existing_header_is_updated(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            self.write_profile(root)
            source = root / "Foo.java"
            source.write_text(
                "/*\n"
                " * Copyright 2024 ACME\n"
                " * All rights reserved\n"
                " */\n"
                "\n"
                "class Foo {}\n",
                encoding="utf-8",
            )

            result = self.run_script(root, "--year", "2026", "Foo.java")

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Updated 1 file(s).", result.stdout)
            self.assertIn("Foo.java", result.stdout)
            self.assertEqual(result.stderr, "")
            self.assertEqual(
                source.read_text(encoding="utf-8"),
                "/*\n"
                " * Copyright 2026 ACME\n"
                " * All rights reserved\n"
                " */\n"
                "\n"
                "class Foo {}\n",
            )

    def test_html_header_is_updated(self) -> None:
        # HTML files carry the same `<!-- ~ ... -->` header as XML files.
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            self.write_profile(root)
            source = root / "single.html"
            source.write_text(
                "<!--\n"
                "  ~ Copyright 2024 ACME\n"
                "  ~ All rights reserved\n"
                "  -->\n"
                "\n"
                '{{ define "main" }}{{ .Content }}{{ end }}\n',
                encoding="utf-8",
            )

            result = self.run_script(root, "--year", "2026", "single.html")

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Updated 1 file(s).", result.stdout)
            self.assertEqual(
                source.read_text(encoding="utf-8"),
                "<!--\n"
                "  ~ Copyright 2026 ACME\n"
                "  ~ All rights reserved\n"
                "  -->\n"
                "\n"
                '{{ define "main" }}{{ .Content }}{{ end }}\n',
            )

    def test_html_template_without_header_is_unchanged(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            self.write_profile(root)
            source = root / "date.html"
            original = '{{- /* Renders a date. */ -}}\n<p>{{ .Get "date" }}</p>\n'
            source.write_text(original, encoding="utf-8")

            result = self.run_script(root, "--year", "2026", "date.html")

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Updated 0 file(s).", result.stdout)
            self.assertEqual(source.read_text(encoding="utf-8"), original)

    def test_hash_header_update_preserves_doc_comment_after_blank_line(self) -> None:
        # Regression test: a hash-style header followed by a blank line and
        # then an unrelated doc comment (e.g. script usage notes) must keep
        # that doc comment. The header-detection loop must stop at the first
        # blank line, since blank notice-paragraph separators are rendered
        # as a bare "#", never as a truly empty line.
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            self.write_profile(root)
            source = root / "run.sh"
            source.write_text(
                "#!/usr/bin/env bash\n"
                "\n"
                "# Copyright 2024 ACME\n"
                "# All rights reserved\n"
                "\n"
                "# Does something useful.\n"
                "#\n"
                "# Params:\n"
                "#   1. A thing.\n"
                "\n"
                "echo hello\n",
                encoding="utf-8",
            )

            result = self.run_script(root, "--year", "2026", "run.sh")

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Updated 1 file(s).", result.stdout)
            self.assertEqual(
                source.read_text(encoding="utf-8"),
                "#!/usr/bin/env bash\n"
                "\n"
                "# Copyright 2026 ACME\n"
                "# All rights reserved\n"
                "\n"
                "# Does something useful.\n"
                "#\n"
                "# Params:\n"
                "#   1. A thing.\n"
                "\n"
                "echo hello\n",
            )

    def test_hash_header_with_real_blank_line_separator_is_still_updated(self) -> None:
        # Regression test: some legacy/hand-written headers use a genuine
        # blank line as their own internal paragraph separator (rather than
        # the bare "#" a freshly rendered header uses). The header-detection
        # loop must not stop at that blank line before "All rights reserved"
        # has been seen, or the stale header is silently left unchanged.
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            self.write_profile(root)
            source = root / "run.sh"
            source.write_text(
                "#!/usr/bin/env bash\n"
                "\n"
                "# Copyright 2024 ACME\n"
                "\n"
                "# All rights reserved\n"
                "\n"
                "echo hello\n",
                encoding="utf-8",
            )

            result = self.run_script(root, "--year", "2026", "run.sh")

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Updated 1 file(s).", result.stdout)
            self.assertEqual(
                source.read_text(encoding="utf-8"),
                "#!/usr/bin/env bash\n"
                "\n"
                "# Copyright 2026 ACME\n"
                "# All rights reserved\n"
                "\n"
                "echo hello\n",
            )

    def test_default_run_skips_tracked_files_deleted_from_working_tree(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            self.write_profile(root)
            source = root / "Foo.java"
            source.write_text("class Foo {}\n", encoding="utf-8")

            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            subprocess.run(["git", "add", "Foo.java"], cwd=root, check=True)
            source.unlink()

            result = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--root",
                    str(root),
                    "--dry-run",
                ],
                check=False,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Would update 0 file(s).", result.stdout)
            self.assertEqual(result.stderr, "")

    def test_consumer_repo_skips_build_src_except_module_gradle_kts(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            self.write_profile(root)
            self.declare_config_submodule(root)
            kotlin_dir = root / "buildSrc" / "src" / "main" / "kotlin"
            distributed = kotlin_dir / "jvm-module.gradle.kts"
            owned = kotlin_dir / "module.gradle.kts"
            self.write_file(distributed, STALE_BLOCK + "plugins { }\n")
            self.write_file(owned, STALE_BLOCK + "plugins { }\n")

            result = self.run_script(
                root,
                "--year",
                "2026",
                "buildSrc/src/main/kotlin/jvm-module.gradle.kts",
                "buildSrc/src/main/kotlin/module.gradle.kts",
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Updated 1 file(s).", result.stdout)
            self.assertEqual(
                distributed.read_text(encoding="utf-8"),
                STALE_BLOCK + "plugins { }\n",
            )
            self.assertEqual(
                owned.read_text(encoding="utf-8"),
                FRESH_BLOCK + "plugins { }\n",
            )

    def test_repo_without_config_submodule_updates_build_src(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            self.write_profile(root)
            source = root / "buildSrc" / "src" / "main" / "kotlin" / "jvm-module.gradle.kts"
            self.write_file(source, STALE_BLOCK + "plugins { }\n")

            result = self.run_script(
                root,
                "--year",
                "2026",
                "buildSrc/src/main/kotlin/jvm-module.gradle.kts",
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Updated 1 file(s).", result.stdout)
            self.assertEqual(
                source.read_text(encoding="utf-8"),
                FRESH_BLOCK + "plugins { }\n",
            )

    def test_consumer_repo_skips_distributed_workflows_only(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            self.write_profile(root)
            self.declare_config_submodule(root)
            # The submodule distributes workflows from both of its directories.
            self.write_file(
                root / "config" / ".github" / "workflows" / "build-on-ubuntu.yml",
                "name: Build\n",
            )
            self.write_file(
                root / "config" / ".github-workflows" / "publish.yml",
                "name: Publish\n",
            )
            workflows = root / ".github" / "workflows"
            for name in ("build-on-ubuntu.yml", "publish.yml", "custom-build.yml"):
                self.write_file(workflows / name, STALE_HASH + "name: CI\n")

            result = self.run_script(
                root,
                "--year",
                "2026",
                ".github/workflows/build-on-ubuntu.yml",
                ".github/workflows/publish.yml",
                ".github/workflows/custom-build.yml",
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Updated 1 file(s).", result.stdout)
            self.assertEqual(
                (workflows / "build-on-ubuntu.yml").read_text(encoding="utf-8"),
                STALE_HASH + "name: CI\n",
            )
            self.assertEqual(
                (workflows / "publish.yml").read_text(encoding="utf-8"),
                STALE_HASH + "name: CI\n",
            )
            self.assertEqual(
                (workflows / "custom-build.yml").read_text(encoding="utf-8"),
                FRESH_HASH + "name: CI\n",
            )

    def test_consumer_repo_stamps_workflows_when_config_not_checked_out(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            self.write_profile(root)
            self.declare_config_submodule(root)
            workflow = root / ".github" / "workflows" / "build-on-ubuntu.yml"
            self.write_file(workflow, STALE_HASH + "name: CI\n")

            result = self.run_script(
                root, "--year", "2026", ".github/workflows/build-on-ubuntu.yml"
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Updated 1 file(s).", result.stdout)
            self.assertEqual(
                workflow.read_text(encoding="utf-8"),
                FRESH_HASH + "name: CI\n",
            )

    def test_consumer_repo_default_run_skips_distributed_files(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            self.write_profile(root)
            self.declare_config_submodule(root)
            kotlin_dir = root / "buildSrc" / "src" / "main" / "kotlin"
            self.write_file(
                kotlin_dir / "jvm-module.gradle.kts", STALE_BLOCK + "plugins { }\n"
            )
            self.write_file(
                kotlin_dir / "module.gradle.kts", STALE_BLOCK + "plugins { }\n"
            )
            self.write_file(root / "gradle.properties", STALE_HASH + "key=value\n")
            self.write_file(root / "Foo.java", STALE_BLOCK + "class Foo {}\n")

            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            subprocess.run(["git", "add", "-A"], cwd=root, check=True)

            result = self.run_script(root, "--year", "2026")

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Updated 2 file(s).", result.stdout)
            self.assertIn("Foo.java", result.stdout)
            self.assertIn("buildSrc/src/main/kotlin/module.gradle.kts", result.stdout)
            self.assertEqual(
                (kotlin_dir / "jvm-module.gradle.kts").read_text(encoding="utf-8"),
                STALE_BLOCK + "plugins { }\n",
            )
            self.assertEqual(
                (root / "gradle.properties").read_text(encoding="utf-8"),
                STALE_HASH + "key=value\n",
            )
            self.assertEqual(
                (kotlin_dir / "module.gradle.kts").read_text(encoding="utf-8"),
                FRESH_BLOCK + "plugins { }\n",
            )
            self.assertEqual(
                (root / "Foo.java").read_text(encoding="utf-8"),
                FRESH_BLOCK + "class Foo {}\n",
            )

    def test_existing_header_retains_third_party_attribution(self) -> None:
        # Regression test: files derived from an Apache-2.0 upstream (e.g. Flogger)
        # carry a dual-attribution first line. Apache-2.0 §4(c) requires
        # retaining the upstream credit, so re-stamping must keep it and
        # refresh only the profile holder's (TeamDev) year — never collapse
        # the line to a TeamDev-only notice.
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            self.write_derived_profile(root)
            source = root / "AbstractLogger.kt"
            source.write_text(
                "/*\n"
                " * Copyright 2023, The Flogger Authors; 2025, TeamDev."
                " All rights reserved.\n"
                " *\n"
                " * Licensed under the Apache License.\n"
                " */\n"
                "\n"
                "package io.spine.logging\n",
                encoding="utf-8",
            )

            result = self.run_script(root, "--year", "2026", "AbstractLogger.kt")

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Updated 1 file(s).", result.stdout)
            self.assertEqual(
                source.read_text(encoding="utf-8"),
                "/*\n"
                " * Copyright 2023, The Flogger Authors; 2026, TeamDev."
                " All rights reserved.\n"
                " *\n"
                " * Licensed under the Apache License.\n"
                " */\n"
                "\n"
                "package io.spine.logging\n",
            )

    def test_third_party_attribution_update_is_idempotent(self) -> None:
        # A header already crediting the upstream and carrying the current
        # year must be left untouched on a re-run.
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            self.write_derived_profile(root)
            source = root / "AbstractLogger.kt"
            current = (
                "/*\n"
                " * Copyright 2023, The Flogger Authors; 2026, TeamDev."
                " All rights reserved.\n"
                " *\n"
                " * Licensed under the Apache License.\n"
                " */\n"
                "\n"
                "package io.spine.logging\n"
            )
            source.write_text(current, encoding="utf-8")

            result = self.run_script(root, "--year", "2026", "AbstractLogger.kt")

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Updated 0 file(s).", result.stdout)
            self.assertEqual(source.read_text(encoding="utf-8"), current)

    def test_multiple_third_party_holders_are_all_retained(self) -> None:
        # Generality: every holder listed ahead of the profile's own is kept
        # verbatim; only the trailing (profile-holder) year is refreshed.
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            self.write_derived_profile(root)
            source = root / "ValueQueue.kt"
            source.write_text(
                "/*\n"
                " * Copyright 2015, Google Inc.; 2023, The Flogger Authors;"
                " 2024, TeamDev. All rights reserved.\n"
                " *\n"
                " * Licensed under the Apache License.\n"
                " */\n"
                "\n"
                "package io.spine.logging\n",
                encoding="utf-8",
            )

            result = self.run_script(root, "--year", "2026", "ValueQueue.kt")

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Updated 1 file(s).", result.stdout)
            self.assertEqual(
                source.read_text(encoding="utf-8"),
                "/*\n"
                " * Copyright 2015, Google Inc.; 2023, The Flogger Authors;"
                " 2026, TeamDev. All rights reserved.\n"
                " *\n"
                " * Licensed under the Apache License.\n"
                " */\n"
                "\n"
                "package io.spine.logging\n",
            )

    def test_third_party_notice_on_its_own_line_is_retained(self) -> None:
        # Regression test: `logging` credits Flogger on a line of its own,
        # above the profile holder's line. Re-stamping refreshes only the
        # profile holder's line and keeps the upstream notice verbatim.
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            self.write_derived_profile(root, self.CODEMATTERS_LINE)
            source = root / "LogSiteKey.kt"
            source.write_text(
                "/*\n"
                " * Copyright 2023, The Flogger Authors.\n"
                " * Copyright 2025 CodeMatters, Lda.\n"
                " *\n"
                " * Licensed under the Apache License.\n"
                " */\n"
                "\n"
                "package io.spine.logging\n",
                encoding="utf-8",
            )

            result = self.run_script(root, "--year", "2026", "LogSiteKey.kt")

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Updated 1 file(s).", result.stdout)
            self.assertEqual(
                source.read_text(encoding="utf-8"),
                "/*\n"
                " * Copyright 2023, The Flogger Authors.\n"
                " * Copyright 2026 CodeMatters, Lda.\n"
                " *\n"
                " * Licensed under the Apache License.\n"
                " */\n"
                "\n"
                "package io.spine.logging\n",
            )

    def test_third_party_notice_on_its_own_line_update_is_idempotent(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            self.write_derived_profile(root, self.CODEMATTERS_LINE)
            source = root / "LogSiteKey.kt"
            current = (
                "/*\n"
                " * Copyright 2023, The Flogger Authors.\n"
                " * Copyright 2026 CodeMatters, Lda.\n"
                " *\n"
                " * Licensed under the Apache License.\n"
                " */\n"
                "\n"
                "package io.spine.logging\n"
            )
            source.write_text(current, encoding="utf-8")

            result = self.run_script(root, "--year", "2026", "LogSiteKey.kt")

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Updated 0 file(s).", result.stdout)
            self.assertEqual(source.read_text(encoding="utf-8"), current)

    def test_holder_change_keeps_third_party_notice_on_its_own_line(self) -> None:
        # The profile's holder changed since the header was stamped, so no
        # line fits the profile: the last copyright line is the former
        # holder's and is replaced, while the upstream notice above it stays.
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            self.write_derived_profile(root, self.CODEMATTERS_LINE)
            source = root / "LogSiteKey.kt"
            source.write_text(
                "/*\n"
                " * Copyright 2023, The Flogger Authors.\n"
                " * Copyright 2025, TeamDev. All rights reserved.\n"
                " *\n"
                " * Licensed under the Apache License.\n"
                " */\n"
                "\n"
                "package io.spine.logging\n",
                encoding="utf-8",
            )

            result = self.run_script(root, "--year", "2026", "LogSiteKey.kt")

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(
                source.read_text(encoding="utf-8"),
                "/*\n"
                " * Copyright 2023, The Flogger Authors.\n"
                " * Copyright 2026 CodeMatters, Lda.\n"
                " *\n"
                " * Licensed under the Apache License.\n"
                " */\n"
                "\n"
                "package io.spine.logging\n",
            )

    def test_holder_change_moves_third_party_segments_to_their_own_line(self) -> None:
        # Regression test: the `2.0.0-M1` wave switched `logging` from the
        # TeamDev profile to the CodeMatters one, and the `;`-separated
        # Flogger credit was dropped. The segments ahead of the former holder
        # become a notice of their own.
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            self.write_derived_profile(root, self.CODEMATTERS_LINE)
            source = root / "ValueQueue.kt"
            source.write_text(
                "/*\n"
                " * Copyright 2015, Google Inc.; 2023, The Flogger Authors;"
                " 2025, TeamDev. All rights reserved.\n"
                " *\n"
                " * Licensed under the Apache License.\n"
                " */\n"
                "\n"
                "package io.spine.logging\n",
                encoding="utf-8",
            )

            result = self.run_script(root, "--year", "2026", "ValueQueue.kt")

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(
                source.read_text(encoding="utf-8"),
                "/*\n"
                " * Copyright 2015, Google Inc.; 2023, The Flogger Authors.\n"
                " * Copyright 2026 CodeMatters, Lda.\n"
                " *\n"
                " * Licensed under the Apache License.\n"
                " */\n"
                "\n"
                "package io.spine.logging\n",
            )

            rerun = self.run_script(root, "--year", "2026", "ValueQueue.kt")

            self.assertEqual(rerun.returncode, 0, rerun.stderr)
            self.assertIn("Updated 0 file(s).", rerun.stdout)

    def test_segments_of_every_line_that_fits_the_profile_are_retained(self) -> None:
        # Regression test (Codex on agents#74): two lines fit the profile, and
        # only the earlier one credits the upstream. The credit must survive
        # the merge into the one line stamped, and a holder named on both lines
        # is kept once.
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            self.write_derived_profile(root)
            first = root / "First.kt"
            first.write_text(
                "/*\n"
                " * Copyright 2023, The Flogger Authors; 2024, TeamDev."
                " All rights reserved.\n"
                " * Copyright 2025, TeamDev. All rights reserved.\n"
                " *\n"
                " * Licensed under the Apache License.\n"
                " */\n"
                "\n"
                "package io.spine.logging\n",
                encoding="utf-8",
            )
            second = root / "Second.kt"
            second.write_text(
                "/*\n"
                " * Copyright 2015, Google Inc.; 2023, The Flogger Authors;"
                " 2024, TeamDev. All rights reserved.\n"
                " * Copyright 2023, The Flogger Authors; 2025, TeamDev."
                " All rights reserved.\n"
                " *\n"
                " * Licensed under the Apache License.\n"
                " */\n"
                "\n"
                "package io.spine.logging\n",
                encoding="utf-8",
            )

            result = self.run_script(root, "--year", "2026", "First.kt", "Second.kt")

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(
                first.read_text(encoding="utf-8"),
                "/*\n"
                " * Copyright 2023, The Flogger Authors; 2026, TeamDev."
                " All rights reserved.\n"
                " *\n"
                " * Licensed under the Apache License.\n"
                " */\n"
                "\n"
                "package io.spine.logging\n",
            )
            self.assertEqual(
                second.read_text(encoding="utf-8"),
                "/*\n"
                " * Copyright 2015, Google Inc.; 2023, The Flogger Authors;"
                " 2026, TeamDev. All rights reserved.\n"
                " *\n"
                " * Licensed under the Apache License.\n"
                " */\n"
                "\n"
                "package io.spine.logging\n",
            )

            rerun = self.run_script(root, "--year", "2026", "First.kt", "Second.kt")

            self.assertIn("Updated 0 file(s).", rerun.stdout)

    def test_segments_of_an_earlier_fitting_line_survive_with_codematters(self) -> None:
        # Regression test (Copilot on agents#74): the same layout with the
        # CodeMatters profile, whose holder follows the year without a comma.
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            self.write_derived_profile(root, self.CODEMATTERS_LINE)
            source = root / "LogSiteKey.kt"
            source.write_text(
                "/*\n"
                " * Copyright 2023, The Flogger Authors; 2025 CodeMatters, Lda.\n"
                " * Copyright 2025 CodeMatters, Lda.\n"
                " *\n"
                " * Licensed under the Apache License.\n"
                " */\n"
                "\n"
                "package io.spine.logging\n",
                encoding="utf-8",
            )

            result = self.run_script(root, "--year", "2026", "LogSiteKey.kt")

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(
                source.read_text(encoding="utf-8"),
                "/*\n"
                " * Copyright 2023, The Flogger Authors; 2026 CodeMatters, Lda.\n"
                " *\n"
                " * Licensed under the Apache License.\n"
                " */\n"
                "\n"
                "package io.spine.logging\n",
            )

    def test_indented_third_party_segments_are_retained(self) -> None:
        # Extra space after the comment marker must not hide the credit.
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            self.write_derived_profile(root)
            source = root / "AbstractLogger.kt"
            source.write_text(
                "/*\n"
                " *  Copyright 2023, The Flogger Authors; 2025, TeamDev."
                " All rights reserved.\n"
                " *\n"
                " * Licensed under the Apache License.\n"
                " */\n"
                "\n"
                "package io.spine.logging\n",
                encoding="utf-8",
            )

            result = self.run_script(root, "--year", "2026", "AbstractLogger.kt")

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(
                source.read_text(encoding="utf-8"),
                "/*\n"
                " * Copyright 2023, The Flogger Authors; 2026, TeamDev."
                " All rights reserved.\n"
                " *\n"
                " * Licensed under the Apache License.\n"
                " */\n"
                "\n"
                "package io.spine.logging\n",
            )

    def test_third_party_notice_is_retained_in_hash_and_xml_headers(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            self.write_derived_profile(root, self.CODEMATTERS_LINE)
            hash_source = root / "app.yml"
            hash_source.write_text(
                "# Copyright 2023, The Flogger Authors.\n"
                "# Copyright 2025 CodeMatters, Lda.\n"
                "#\n"
                "# Licensed under the Apache License.\n"
                "\n"
                "key: value\n",
                encoding="utf-8",
            )
            xml_source = root / "layout.xml"
            xml_source.write_text(
                "<!--\n"
                "  ~ Copyright 2023, The Flogger Authors.\n"
                "  ~ Copyright 2025 CodeMatters, Lda.\n"
                "  ~\n"
                "  ~ Licensed under the Apache License.\n"
                "  -->\n"
                "\n"
                "<root/>\n",
                encoding="utf-8",
            )

            result = self.run_script(root, "--year", "2026", "app.yml", "layout.xml")

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Updated 2 file(s).", result.stdout)
            self.assertEqual(
                hash_source.read_text(encoding="utf-8"),
                "# Copyright 2023, The Flogger Authors.\n"
                "# Copyright 2026 CodeMatters, Lda.\n"
                "#\n"
                "# Licensed under the Apache License.\n"
                "\n"
                "key: value\n",
            )
            self.assertEqual(
                xml_source.read_text(encoding="utf-8"),
                "<!--\n"
                "  ~ Copyright 2023, The Flogger Authors.\n"
                "  ~ Copyright 2026 CodeMatters, Lda.\n"
                "  ~\n"
                "  ~ Licensed under the Apache License.\n"
                "  -->\n"
                "\n"
                "<root/>\n",
            )

    def test_profile_with_two_copyright_lines_is_stamped_once(self) -> None:
        # The profile's own second copyright line comes back with the notice
        # and must not be carried over as well, or each run would repeat it.
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            self.write_derived_profile(root, self.ACME_WIDGETS_LINES)
            source = root / "Widget.kt"
            source.write_text(
                "/*\n"
                " * Copyright 2025 ACME.\n"
                " * Copyright 2025 Widgets.\n"
                " *\n"
                " * Licensed under the Apache License.\n"
                " */\n"
                "\n"
                "package io.spine.widget\n",
                encoding="utf-8",
            )

            result = self.run_script(root, "--year", "2026", "Widget.kt")

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(
                source.read_text(encoding="utf-8"),
                "/*\n"
                " * Copyright 2026 ACME.\n"
                " * Copyright 2026 Widgets.\n"
                " *\n"
                " * Licensed under the Apache License.\n"
                " */\n"
                "\n"
                "package io.spine.widget\n",
            )

    def test_further_profile_line_is_refreshed_from_a_year_range(self) -> None:
        # Regression test (Copilot on agents#74): an old line with a year
        # range fits the profile's second copyright line and is refreshed,
        # not kept beside it.
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            self.write_derived_profile(root, self.ACME_WIDGETS_LINES)
            source = root / "Widget.kt"
            source.write_text(
                "/*\n"
                " * Copyright 2025 ACME.\n"
                " * Copyright 2020-2025 Widgets.\n"
                " *\n"
                " * Licensed under the Apache License.\n"
                " */\n"
                "\n"
                "package io.spine.widget\n",
                encoding="utf-8",
            )

            result = self.run_script(root, "--year", "2026", "Widget.kt")

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(
                source.read_text(encoding="utf-8"),
                "/*\n"
                " * Copyright 2026 ACME.\n"
                " * Copyright 2026 Widgets.\n"
                " *\n"
                " * Licensed under the Apache License.\n"
                " */\n"
                "\n"
                "package io.spine.widget\n",
            )

    def test_further_profile_line_keeps_its_upstream_segments(self) -> None:
        # Regression test (Copilot on agents#74): the upstream credit on the
        # profile's second copyright line is kept, and its year refreshed.
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            self.write_derived_profile(root, self.ACME_WIDGETS_LINES)
            source = root / "Widget.kt"
            source.write_text(
                "/*\n"
                " * Copyright 2025 ACME.\n"
                " * Copyright 2023, The Flogger Authors; 2025 Widgets.\n"
                " *\n"
                " * Licensed under the Apache License.\n"
                " */\n"
                "\n"
                "package io.spine.widget\n",
                encoding="utf-8",
            )

            result = self.run_script(root, "--year", "2026", "Widget.kt")

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(
                source.read_text(encoding="utf-8"),
                "/*\n"
                " * Copyright 2026 ACME.\n"
                " * Copyright 2023, The Flogger Authors; 2026 Widgets.\n"
                " *\n"
                " * Licensed under the Apache License.\n"
                " */\n"
                "\n"
                "package io.spine.widget\n",
            )

            rerun = self.run_script(root, "--year", "2026", "Widget.kt")

            self.assertIn("Updated 0 file(s).", rerun.stdout)

    def test_profile_opening_with_spdx_keeps_third_party_notice(self) -> None:
        # Regression test (Copilot on agents#74): the profile's first line is
        # an SPDX identifier, so no old line fits it, but its holder's line is
        # present. That is not a holder change, and the upstream notice stays.
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            self.write_derived_profile(
                root,
                "SPDX-License-Identifier: Apache-2.0&#10;"
                "Copyright ${today.year} CodeMatters, Lda.",
            )
            source = root / "LogSiteKey.kt"
            source.write_text(
                "/*\n"
                " * SPDX-License-Identifier: Apache-2.0\n"
                " * Copyright 2023, The Flogger Authors.\n"
                " * Copyright 2025 CodeMatters, Lda.\n"
                " *\n"
                " * Licensed under the Apache License.\n"
                " */\n"
                "\n"
                "package io.spine.logging\n",
                encoding="utf-8",
            )

            result = self.run_script(root, "--year", "2026", "LogSiteKey.kt")

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(
                source.read_text(encoding="utf-8"),
                "/*\n"
                " * Copyright 2023, The Flogger Authors.\n"
                " * SPDX-License-Identifier: Apache-2.0\n"
                " * Copyright 2026 CodeMatters, Lda.\n"
                " *\n"
                " * Licensed under the Apache License.\n"
                " */\n"
                "\n"
                "package io.spine.logging\n",
            )

            rerun = self.run_script(root, "--year", "2026", "LogSiteKey.kt")

            self.assertIn("Updated 0 file(s).", rerun.stdout)

    def test_holder_change_replaces_a_single_notice(self) -> None:
        # Without an upstream credit, the former holder's notice is replaced
        # as before.
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            self.write_derived_profile(root, self.CODEMATTERS_LINE)
            source = root / "Plain.kt"
            source.write_text(
                "/*\n"
                " * Copyright 2025, TeamDev. All rights reserved.\n"
                " *\n"
                " * Licensed under the Apache License.\n"
                " */\n"
                "\n"
                "package io.spine.logging\n",
                encoding="utf-8",
            )

            result = self.run_script(root, "--year", "2026", "Plain.kt")

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(
                source.read_text(encoding="utf-8"),
                "/*\n"
                " * Copyright 2026 CodeMatters, Lda.\n"
                " *\n"
                " * Licensed under the Apache License.\n"
                " */\n"
                "\n"
                "package io.spine.logging\n",
            )

    def test_source_package_named_build_is_updated(self) -> None:
        # Regression test: `build` names both Gradle's output directory and an
        # ordinary source package (`io.spine.dependency.build`). Matching the
        # name at any depth skipped the package, so files there silently kept
        # a stale header. Inside a source tree the name is a package.
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            self.write_profile(root)
            relative = "buildSrc/src/main/kotlin/io/spine/dependency/build/Pmd.kt"
            source = root / relative
            self.write_file(source, STALE_BLOCK + "object Pmd\n")

            result = self.run_script(root, "--year", "2026", relative)

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Updated 1 file(s).", result.stdout)
            self.assertEqual(
                source.read_text(encoding="utf-8"),
                FRESH_BLOCK + "object Pmd\n",
            )

    def test_default_run_updates_source_package_named_build(self) -> None:
        # The same case on the tracked-files path, which is how the repo-wide
        # refresh reaches these files.
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            self.write_profile(root)
            relative = "buildSrc/src/main/kotlin/io/spine/dependency/build/Ksp.kt"
            source = root / relative
            self.write_file(source, STALE_BLOCK + "object Ksp\n")

            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            subprocess.run(["git", "add", relative], cwd=root, check=True)

            result = self.run_script(root, "--year", "2026")

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Updated 1 file(s).", result.stdout)
            self.assertEqual(
                source.read_text(encoding="utf-8"),
                FRESH_BLOCK + "object Ksp\n",
            )

    def test_gradle_output_directory_is_still_skipped(self) -> None:
        # The counterpart to the two tests above: outside a source tree the
        # same name still denotes build output and must stay excluded.
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            self.write_profile(root)
            generated = "buildSrc/build/generated/Generated.kt"
            source = root / generated
            self.write_file(source, STALE_BLOCK + "object Generated\n")

            result = self.run_script(root, "--year", "2026", generated)

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Updated 0 file(s).", result.stdout)
            self.assertEqual(
                source.read_text(encoding="utf-8"),
                STALE_BLOCK + "object Generated\n",
            )

    def test_generated_tree_inside_source_root_is_skipped(self) -> None:
        # `generated` is excluded by name, not by position: `coding.md` treats
        # every `**/generated/**` path as generated, so a generated tree laid
        # out inside a source root must stay excluded even though the
        # positional rule would otherwise admit it.
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            self.write_profile(root)
            generated = "module/src/main/generated/Foo.java"
            source = root / generated
            self.write_file(source, STALE_BLOCK + "class Foo {}\n")

            result = self.run_script(root, "--year", "2026", generated)

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Updated 0 file(s).", result.stdout)
            self.assertEqual(
                source.read_text(encoding="utf-8"),
                STALE_BLOCK + "class Foo {}\n",
            )

    @staticmethod
    def run_script(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [
                sys.executable,
                str(SCRIPT),
                "--root",
                str(root),
                *args,
            ],
            check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )

    @staticmethod
    def write_file(path: Path, content: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    @staticmethod
    def declare_config_submodule(root: Path) -> None:
        (root / ".gitmodules").write_text(
            '[submodule "config"]\n'
            "\tpath = config\n"
            "\turl = https://github.com/SpineEventEngine/config.git\n",
            encoding="utf-8",
        )

    @staticmethod
    def write_profile(root: Path) -> None:
        copyright_dir = root / ".idea" / "copyright"
        copyright_dir.mkdir(parents=True)
        (copyright_dir / "profiles_settings.xml").write_text(
            '<component name="CopyrightManager">'
            '<settings default="Default" />'
            "</component>\n",
            encoding="utf-8",
        )
        (copyright_dir / "Default.xml").write_text(
            '<component name="CopyrightManager">'
            "<copyright>"
            '<option name="notice" '
            'value="Copyright ${today.year} ACME&#10;All rights reserved" />'
            "</copyright>"
            "</component>\n",
            encoding="utf-8",
        )

    TEAMDEV_LINE = "Copyright ${today.year}, TeamDev. All rights reserved."
    CODEMATTERS_LINE = "Copyright ${today.year} CodeMatters, Lda."
    ACME_WIDGETS_LINES = (
        "Copyright ${today.year} ACME.&#10;Copyright ${today.year} Widgets."
    )

    @classmethod
    def write_derived_profile(cls, root: Path, first_line: str = TEAMDEV_LINE) -> None:
        # A profile shaped like the real ones: the holder's line comes first,
        # then the license. In the TeamDev one, the holder and "All rights
        # reserved." share that line, so an upstream credit can sit inside it.
        copyright_dir = root / ".idea" / "copyright"
        copyright_dir.mkdir(parents=True)
        (copyright_dir / "profiles_settings.xml").write_text(
            '<component name="CopyrightManager">'
            '<settings default="Default" />'
            "</component>\n",
            encoding="utf-8",
        )
        (copyright_dir / "Default.xml").write_text(
            '<component name="CopyrightManager">'
            "<copyright>"
            '<option name="notice" value="'
            f"{first_line}"
            "&#10;&#10;Licensed under the Apache License."
            '" />'
            "</copyright>"
            "</component>\n",
            encoding="utf-8",
        )


if __name__ == "__main__":
    unittest.main()
