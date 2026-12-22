import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml
from copier import run_copy, run_update

ROOT = Path(__file__).parents[1]


def git(cwd: Path, *args: str) -> str:
    identity = ["-c", "user.name=test", "-c", "user.email=test@example.com"]
    result = subprocess.run(
        ["git", *identity, *args], cwd=cwd, check=True, capture_output=True, text=True
    )
    return result.stdout


def commit_all(repo: Path, message: str) -> None:
    git(repo, "add", "-A")
    git(repo, "commit", "-m", message)


@pytest.fixture
def template(tmp_path: Path) -> Path:
    """作業ツリーの内容を v0.1.0 としてタグ付けしたテンプレートリポジトリ。"""
    repo = tmp_path / "template"
    repo.mkdir()
    shutil.copy(ROOT / "copier.yml", repo)
    shutil.copytree(ROOT / "batch-template", repo / "batch-template")
    git(repo, "init", "-b", "main")
    commit_all(repo, "v0.1.0")
    git(repo, "tag", "v0.1.0")
    return repo


@pytest.fixture
def project(template: Path, tmp_path: Path) -> Path:
    dst = tmp_path / "project"
    run_copy(
        str(template),
        dst,
        data={"project_name": "My-batch.job"},
        defaults=True,
        quiet=True,
    )
    git(dst, "init", "-b", "main")
    commit_all(dst, "init")
    return dst


def release_readme_change(template: Path) -> None:
    readme = template / "batch-template/README.md.jinja"
    readme.write_text(readme.read_text().replace("## 実行", "## 使い方"))
    commit_all(template, "v0.2.0")
    git(template, "tag", "v0.2.0")


def test_project_name_is_embedded(project: Path) -> None:
    assert (project / "README.md").read_text().startswith("# My-batch.job\n")
    assert (project / "src/my_batch_job/main.py").is_file()
    answers = yaml.safe_load((project / ".copier-answers.yml").read_text())
    assert answers["project_name"] == "My-batch.job"
    assert answers["_commit"] == "v0.1.0"
    assert "package_name" not in answers
    # Actions の式が Jinja に展開されず、そのまま残っていること
    workflow = (project / ".github/workflows/copier-update.yml").read_text()
    assert "${{ secrets.GH_APP_PRIVATE_KEY }}" in workflow
    assert not list(project.rglob("*.jinja"))


def test_generated_project_passes_its_tests(project: Path, tmp_path: Path) -> None:
    # このリポジトリの仮想環境を使い回さず、生成先専用の環境を作らせる
    env = {k: v for k, v in os.environ.items() if k != "VIRTUAL_ENV"}
    env["POETRY_VIRTUALENVS_PATH"] = str(tmp_path / "venvs")
    commands = (
        ["check", "--lock"],
        ["install"],
        ["run", "My-batch.job"],
        ["run", "pytest"],
    )
    for command in commands:
        subprocess.run(["poetry", *command], cwd=project, env=env, check=True)


@pytest.mark.parametrize("name", ["1batch", "バッチ", "batch-", "a b"])
def test_invalid_project_name_is_rejected(
    template: Path, tmp_path: Path, name: str
) -> None:
    with pytest.raises(ValueError):
        run_copy(
            str(template),
            tmp_path / "bad",
            data={"project_name": name},
            defaults=True,
            quiet=True,
        )


def update(project: Path) -> None:
    run_update(project, defaults=True, overwrite=True, conflict="inline", quiet=True)


def test_update_applies_cleanly(template: Path, project: Path) -> None:
    release_readme_change(template)
    update(project)
    assert "## 使い方" in (project / "README.md").read_text()
    assert "<<<<<<<" not in (project / "README.md").read_text()


def test_update_conflict_leaves_inline_markers(template: Path, project: Path) -> None:
    readme = project / "README.md"
    readme.write_text(readme.read_text().replace("## 実行", "## 独自の見出し"))
    commit_all(project, "customize")
    release_readme_change(template)

    update(project)

    # ワークフローと CI が検出するマーカー
    assert re.search(
        r"^<<<<<<< before updating\n## 独自の見出し\n=======\n## 使い方\n>>>>>>> after updating$",
        readme.read_text(),
        re.MULTILINE,
    )


def test_poetry_lock_is_copied_only_on_creation(template: Path, project: Path) -> None:
    assert (project / "poetry.lock").is_file()
    (project / "poetry.lock").write_text("# locked by the project\n")
    commit_all(project, "relock")
    lock = template / "batch-template/poetry.lock"
    lock.write_text(lock.read_text() + "# changed in the template\n")
    commit_all(template, "v0.2.0")
    git(template, "tag", "v0.2.0")

    update(project)

    assert (project / "poetry.lock").read_text() == "# locked by the project\n"
    assert git(project, "status", "--porcelain").splitlines() == [
        " M .copier-answers.yml"
    ]
