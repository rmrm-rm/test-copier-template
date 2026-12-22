import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml
from copier import run_copy, run_update

ROOT = Path(__file__).parents[1]
COMMON = "template/{{ common_template }}"
BATCH = "template/{{ batch_template }}"
LAMBDA = "template/{{ lambda_template }}"


def git(cwd: Path, *args: str) -> str:
    identity = ["-c", "user.name=test", "-c", "user.email=test@example.com"]
    result = subprocess.run(
        ["git", *identity, *args], cwd=cwd, check=True, capture_output=True, text=True
    )
    return result.stdout


def commit_all(repo: Path, message: str) -> None:
    git(repo, "add", "-A")
    git(repo, "commit", "-m", message)


def release(template: Path, tag: str) -> None:
    git(template, "add", "-A")
    git(template, "commit", "--allow-empty", "-m", tag)
    git(template, "tag", tag)


def files(path: Path) -> set[str]:
    return {
        str(p.relative_to(path))
        for p in path.rglob("*")
        if p.is_file() and ".git" not in p.relative_to(path).parts
    }


@pytest.fixture
def template(tmp_path: Path) -> Path:
    """作業ツリーの内容を v0.1.0 としてタグ付けしたテンプレートリポジトリ。"""
    repo = tmp_path / "template"
    repo.mkdir()
    shutil.copy(ROOT / "copier.yml", repo)
    shutil.copytree(ROOT / "template", repo / "template")
    git(repo, "init", "-b", "main")
    release(repo, "v0.1.0")
    return repo


def copy(template: Path, dst: Path, **data: str) -> Path:
    run_copy(str(template), dst, data=data, defaults=True, quiet=True)
    git(dst, "init", "-b", "main")
    commit_all(dst, "init")
    return dst


def update(project: Path) -> None:
    run_update(project, defaults=True, overwrite=True, conflict="inline", quiet=True)


@pytest.fixture
def project(template: Path, tmp_path: Path) -> Path:
    return copy(template, tmp_path / "project", project_name="My-batch.job")


def test_batch_project(project: Path) -> None:
    assert files(project) == {
        ".copier-answers.yml",
        ".github/workflows/ci.yml",
        ".github/workflows/copier-update.yml",
        ".gitignore",
        "README.md",
        "poetry.lock",
        "pyproject.toml",
        "src/my_batch_job/__init__.py",
        "src/my_batch_job/main.py",
        "tests/test_main.py",
    }
    assert (project / "README.md").read_text().startswith("# My-batch.job\n")
    answers = yaml.safe_load((project / ".copier-answers.yml").read_text())
    assert answers["template_type"] == "batch"
    assert answers["project_name"] == "My-batch.job"
    assert answers["_commit"] == "v0.1.0"
    # 計算値は回答ファイルに保存しない
    assert not {"package_name", "common_template", "batch_template"} & answers.keys()
    # Actions の式が Jinja に展開されず、そのまま残っていること
    workflow = (project / ".github/workflows/copier-update.yml").read_text()
    assert "${{ secrets.GH_APP_PRIVATE_KEY }}" in workflow


def test_lambda_project(template: Path, tmp_path: Path) -> None:
    project = copy(
        template, tmp_path / "lambda", template_type="lambda", project_name="my-func"
    )
    assert files(project) == {
        ".copier-answers.yml",
        ".github/workflows/ci.yml",
        ".github/workflows/copier-update.yml",
        ".gitignore",
        "README.md",
        "poetry.lock",
        "pyproject.toml",
        "src/my_func/__init__.py",
        "src/my_func/handler.py",
        "tests/test_handler.py",
    }
    assert "my_func.handler.handler" in (project / "README.md").read_text()


@pytest.mark.parametrize(
    ("template_type", "commands"),
    [
        ("batch", [["run", "my-job"], ["run", "pytest"]]),
        ("lambda", [["run", "pytest"]]),
    ],
)
def test_generated_project_passes_its_tests(
    template: Path, tmp_path: Path, template_type: str, commands: list[list[str]]
) -> None:
    project = copy(
        template, tmp_path / "p", template_type=template_type, project_name="my-job"
    )
    # このリポジトリの仮想環境を使い回さず、生成先専用の環境を作らせる
    env = {k: v for k, v in os.environ.items() if k != "VIRTUAL_ENV"}
    env["POETRY_VIRTUALENVS_PATH"] = str(tmp_path / "venvs")
    for command in [["check", "--lock"], ["install"], *commands]:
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


def test_common_change_reaches_every_type(template: Path, tmp_path: Path) -> None:
    batch = copy(template, tmp_path / "batch", project_name="b")
    lam = copy(template, tmp_path / "lambda", template_type="lambda", project_name="l")
    gitignore = template / COMMON / ".gitignore"
    gitignore.write_text(gitignore.read_text() + "*.log\n")
    release(template, "v0.2.0")

    for project in (batch, lam):
        update(project)
        assert "*.log" in (project / ".gitignore").read_text()


def test_type_change_reaches_only_that_type(template: Path, tmp_path: Path) -> None:
    batch = copy(template, tmp_path / "batch", project_name="b")
    lam = copy(template, tmp_path / "lambda", template_type="lambda", project_name="l")
    main = template / BATCH / "src/{{package_name}}/main.py.jinja"
    main.write_text(main.read_text() + "# changed\n")
    release(template, "v0.2.0")

    update(batch)
    update(lam)
    assert "# changed" in (batch / "src/b/main.py").read_text()
    assert git(lam, "status", "--porcelain").splitlines() == [" M .copier-answers.yml"]


def test_project_without_template_type_updates_as_batch(
    template: Path, project: Path
) -> None:
    # template_type の質問を追加する前に作ったプロジェクト
    answers = project / ".copier-answers.yml"
    answers.write_text(answers.read_text().replace("template_type: batch\n", ""))
    commit_all(project, "old answers")
    release(template, "v0.2.0")

    update(project)

    assert "template_type: batch" in answers.read_text()
    changed = git(project, "status", "--porcelain").splitlines()
    assert changed == [" M .copier-answers.yml"]


def test_update_conflict_leaves_inline_markers(template: Path, project: Path) -> None:
    readme = project / "README.md"
    readme.write_text(readme.read_text().replace("## 実行", "## 独自の見出し"))
    commit_all(project, "customize")
    template_readme = template / COMMON / "README.md.jinja"
    template_readme.write_text(
        template_readme.read_text().replace("## 実行", "## 使い方")
    )
    release(template, "v0.2.0")

    update(project)

    # ワークフローと CI が検出するマーカー
    assert re.search(
        r"^<<<<<<< before updating\n## 独自の見出し\n=======\n## 使い方\n>>>>>>> after updating$",
        readme.read_text(),
        re.MULTILINE,
    )


@pytest.mark.parametrize("folder", [BATCH, LAMBDA])
def test_poetry_lock_is_copied_only_on_creation(
    template: Path, tmp_path: Path, folder: str
) -> None:
    template_type = "batch" if folder == BATCH else "lambda"
    project = copy(
        template, tmp_path / "p", template_type=template_type, project_name="p"
    )
    (project / "poetry.lock").write_text("# locked by the project\n")
    commit_all(project, "relock")
    lock = template / folder / "poetry.lock"
    lock.write_text(lock.read_text() + "# changed in the template\n")
    release(template, "v0.2.0")

    update(project)

    assert (project / "poetry.lock").read_text() == "# locked by the project\n"
    changed = git(project, "status", "--porcelain").splitlines()
    assert changed == [" M .copier-answers.yml"]
