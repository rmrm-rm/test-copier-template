# copier-templates

[Copier](https://copier.readthedocs.io/) のプロジェクトテンプレートと、そこからリポジトリを作成する GitHub Actions を管理するリポジトリです。

```text
copier.yml                                 テンプレートの設定と質問
batch-template/                            バッチ用テンプレート本体
.github/workflows/create-repository.yml    リポジトリ作成
scripts/                                   ワークフローから使うスクリプト
.devcontainer/ , pyproject.toml            テンプレート開発環境（Poetry）
```

## 初期設定

GitHub App の認証情報を、このリポジトリの Actions secrets に登録します。

| Secret | 値 |
| --- | --- |
| `GH_APP_ID` | App ID（Client ID でも可） |
| `GH_APP_PRIVATE_KEY` | 秘密鍵（PEM ファイルの中身全体） |

App には次の Repository permissions（すべて Read and write）が必要です。

- Administration（リポジトリの作成）
- Contents, Workflows（テンプレートの取得、ワークフローを含むファイルの push）
- Secrets（作成先への認証情報の登録）
- Pull requests（更新 PR の作成）

App はこのリポジトリのオーナーに、**All repositories** を対象としてインストールします（これから作るリポジトリも対象に含めるため）。

### 認証情報の扱い

作成先のリポジトリが自分で更新 PR を作れるよう、上の 2 つの secret は作成したリポジトリにも自動で登録されます。
そのため、**作成先のどれか 1 つにでも書き込める人は、ワークフローを通じて App の全権限を使えます。**
秘密鍵を更新したときは、作成済みのリポジトリの secret も更新してください。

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
   poetry run pytest
   ```

2. `main` にマージした後、バージョンタグを付けて push します。

   ```bash
   git tag v0.2.0
   git push origin v0.2.0
   ```

Copier は最新のバージョンタグを参照します。**タグを付けるまで、変更は新規作成にも更新にも反映されません。**

作成したリポジトリでは、毎週月曜 0:00（JST）に `copier update --conflict rej` が動き、更新があれば PR が作られます。
Actions タブの **Copier update** から手動でも実行できます。
コンフリクトした箇所はテンプレート側の内容になり、プロジェクト側で加えていた変更は `*.rej` として PR に含まれます。`*.rej` が残っている間は CI が失敗します。
一度 PR を作ったバージョンについては、PR を閉じた後も作り直しません。

手元で生成結果を確認するには、次のように実行します（`--vcs-ref HEAD` で未リリースの変更も対象になります）。

```bash
poetry run copier copy --vcs-ref HEAD . /tmp/my-batch
```
