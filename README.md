# copier-templates

[Copier](https://copier.readthedocs.io/) のプロジェクトテンプレートと、そこからリポジトリを作成する GitHub Actions を管理するリポジトリです。

```text
copier.yml                                 テンプレートの設定と質問
batch-template/                            バッチ用テンプレート本体
.github/workflows/create-repository.yml    リポジトリ作成
.devcontainer/ , pyproject.toml            テンプレート開発環境
```

## 初期設定

fine-grained personal access token を 2 つ作り、このリポジトリの Actions secrets に登録します。
対象はどちらも、このリポジトリのオーナーの **All repositories** にします（これから作るリポジトリも対象に含めるため）。

| Secret | 用途 | Repository permissions（すべて Read and write） |
| --- | --- | --- |
| `REPO_CREATE_TOKEN` | リポジトリの作成と初回 push | Administration, Contents, Secrets, Workflows |
| `COPIER_UPDATE_TOKEN` | 作成先での更新 PR | Contents, Pull requests, Workflows |

`COPIER_UPDATE_TOKEN` は、作成したリポジトリの Secrets に自動でコピーされます。
トークンを更新したときは、作成済みのリポジトリの Secrets も更新してください。

## リポジトリを作成する

Actions タブの **Create repository** を実行します。

- `repository_name`: 作成するリポジトリ名
- `project_name`: 省略するとリポジトリ名と同じ
- `visibility`: `private`（既定）または `public`

画面上部の **Use this template** ボタンは、このテンプレート開発用リポジトリ自体を複製します。
プロジェクトの作成には使わないでください。

途中で失敗して中身のないリポジトリが残った場合は、削除してから再実行してください。

## テンプレートを更新する

1. 開発コンテナで `batch-template/` を編集し、テストを実行します。

   ```bash
   uv run pytest
   ```

2. `main` にマージした後、バージョンタグを付けて push します。

   ```bash
   git tag v0.2.0
   git push origin v0.2.0
   ```

Copier は最新のバージョンタグを参照します。**タグを付けるまで、変更は新規作成にも更新にも反映されません。**

作成したリポジトリでは、毎週月曜 09:17（JST）に `copier update --conflict rej` が動き、更新があれば PR が作られます。
コンフリクトした箇所はテンプレート側の内容になり、プロジェクト側で加えていた変更は `*.rej` として PR に含まれます。`*.rej` が残っている間は CI が失敗します。
一度 PR を作ったバージョンについては、PR を閉じた後も作り直しません。

手元で生成結果を確認するには、次のように実行します（`--vcs-ref HEAD` で未リリースの変更も対象になります）。

```bash
uv run copier copy --vcs-ref HEAD . /tmp/my-batch
```
