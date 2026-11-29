from pathlib import Path
import subprocess
import sys

from scripts import check_public_language


def test_language_check_reads_tracked_files_and_commit_messages(tmp_path):
    script = tmp_path / "scripts/check_public_language.py"
    script.parent.mkdir()
    script.write_bytes(Path(check_public_language.__file__).read_bytes())
    guide = tmp_path / "README.md"
    guide.write_text("An English guide.\n", encoding="utf-8")

    def git(*args):
        return subprocess.run(
            ["git", "-c", "user.name=Sample Author", "-c", "user.email=sample@example.invalid",
             "-c", "commit.gpgsign=false", *args], cwd=tmp_path, capture_output=True, check=True,
        )

    def check():
        return subprocess.run([sys.executable, str(script)], capture_output=True, text=True)

    git("init", "-q")
    git("add", ".")
    git("commit", "-qm", "Add the sample guide")
    assert check().returncode == 0

    character = chr(0x067E)
    guide.write_text(f"An English guide.\n{character}\n", encoding="utf-8")
    tracked = check()
    assert tracked.returncode == 1 and "README.md:2" in tracked.stderr

    guide.write_text("An English guide.\n", encoding="utf-8")
    git("commit", "--allow-empty", "-qm", f"Test message {character}")
    history = check()
    assert history.returncode == 1 and "commit message" in history.stderr
