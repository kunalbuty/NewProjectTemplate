import subprocess
import tempfile
import unittest
from pathlib import Path

from scripts.repository import set_repository


class RepositoryTests(unittest.TestCase):
    def test_switches_fetch_and_push_without_changing_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)

            def git(*args):
                return subprocess.check_output(["git", "-C", directory, *args], text=True).strip()

            git("init", "--quiet")
            (root / "example.txt").write_text("keep me")
            git("add", "example.txt")
            git(
                "-c",
                "user.name=Test",
                "-c",
                "user.email=test@example.com",
                "commit",
                "-qm",
                "Initial",
            )
            head = git("rev-parse", "HEAD")
            git("remote", "add", "origin", "https://example.com/template.git")
            git("remote", "set-url", "--push", "origin", "https://example.com/template.git")
            target = "git@example.com:owner/new-project.git"
            set_repository(root, target)
            set_repository(root, target)
            self.assertEqual(git("remote", "get-url", "--all", "origin"), target)
            self.assertEqual(git("remote", "get-url", "--push", "--all", "origin"), target)
            self.assertEqual(git("rev-parse", "HEAD"), head)
            self.assertEqual((root / "example.txt").read_text(), "keep me")
            git("remote", "remove", "origin")
            set_repository(root, "https://example.com/new.git")
            self.assertEqual(git("remote", "get-url", "origin"), "https://example.com/new.git")
            nested = root / "nested"
            nested.mkdir()
            with self.assertRaises(ValueError):
                set_repository(nested, target)

    def test_rejects_invalid_or_credential_bearing_urls(self):
        for url in (
            "--help",
            "https://token@example.com/repo",
            "https://host/repo?token=x",
            "ssh://user:password@host/repo",
            "https://",
            "git@host:repo\n",
        ):
            with self.subTest(url=url), self.assertRaises(ValueError):
                set_repository(Path.cwd(), url)


if __name__ == "__main__":
    unittest.main()
