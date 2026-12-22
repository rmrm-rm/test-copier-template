#!/usr/bin/env bash
# 各テンプレートの poetry.lock を、それぞれの pyproject.toml に合わせて作り直す。
# poetry.lock の整合性チェック値は依存関係と requires-python だけから計算されるため、
# どのプロジェクト名で生成しても同じロックファイルが使える。
set -euo pipefail

root="$(cd "$(dirname "$0")/.." && pwd)"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

for template_type in batch lambda; do
  # --vcs-ref HEAD でコミット前の変更も含めて生成する
  poetry -C "$root" run copier copy --quiet --defaults --vcs-ref HEAD \
    --data template_type="$template_type" --data project_name=example \
    "$root" "$work/$template_type"
  (cd "$work/$template_type" && env -u VIRTUAL_ENV poetry lock --no-interaction)
  lock="template/{{ ${template_type}_template }}/poetry.lock"
  cp "$work/$template_type/poetry.lock" "$root/$lock"
  echo "更新しました: $lock"
done
