#!/usr/bin/env bash
# batch-template/poetry.lock を、テンプレートの pyproject.toml に合わせて作り直す。
# poetry.lock の整合性チェック値は依存関係と requires-python だけから計算されるため、
# どのプロジェクト名で生成しても同じロックファイルが使える。
set -euo pipefail

root="$(cd "$(dirname "$0")/.." && pwd)"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

# --vcs-ref HEAD でコミット前の変更も含めて生成する
poetry -C "$root" run copier copy --quiet --defaults --vcs-ref HEAD \
  --data project_name=example "$root" "$work/project"
(cd "$work/project" && env -u VIRTUAL_ENV poetry lock --no-interaction)
cp "$work/project/poetry.lock" "$root/batch-template/poetry.lock"
echo "更新しました: batch-template/poetry.lock"
