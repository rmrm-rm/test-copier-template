# copier-templates

[Copier](https://copier.readthedocs.io/) のプロジェクトテンプレートと、そこからリポジトリを作成する GitHub Actions を管理するリポジトリです。

```text
copier.yml                                 テンプレートの設定と質問
template/                                  テンプレート本体（下記）
.github/workflows/create-repository.yml    リポジトリ作成
scripts/                                   補助スクリプト
.devcontainer/ , pyproject.toml            テンプレート開発環境（Poetry）
```

## テンプレートの構成

1 つのテンプレートで複数の種類のプロジェクトを作ります。種類は `template_type` の質問で選びます。

```text
template/
  {{_copier_conf.answers_file}}.jinja      回答ファイル（.copier-answers.yml）
  {{ common_template }}/                   共通（どの種類でも生成する）
  {{ batch_template }}/                    batch のときだけ生成する
  {{ lambda_template }}/                   lambda のときだけ生成する
```

フォルダ名の値は `copier.yml` の計算値（質問せず、回答ファイルにも保存しない値）で決まります。
値が `.` になったフォルダは中身がプロジェクトのルートに展開され、空文字になったフォルダは生成されません。

- **同じパスのファイルは 1 か所にだけ置けます。** 共通と種類別の両方に置くと、Copier が上書き確認で止まり、自動実行では失敗します。
  種類ごとに中身が違うファイルは各種類のフォルダに置き、ほぼ同じなら共通フォルダに置いて中で `{% if template_type == '...' %}` を使います。
- フォルダ名を `.` にして中身を合流させる方法は、Copier のメンテナーが[ディスカッション](https://github.com/orgs/copier-org/discussions/2121)で紹介したもので、公式ドキュメントには載っていません。
  Copier のバージョンを上げるときは、種類ごとの生成結果を確かめるテストが通ることを確認してください。
- バージョンタグはすべての種類で共通です。ある種類だけを変更してタグを付けても、ほかの種類のプロジェクトにも
  `.copier-answers.yml` だけが変わる更新 PR が作られます。

種類を追加するときは、`copier.yml` の `template_type` の選択肢と計算値（例: `lambda_template`）、
`template/{{ <種類>_template }}/` フォルダ、`scripts/lock_template.sh` の種類一覧、作成ワークフローの選択肢、テストをそろえて追加します。

## 初期設定

GitHub App の認証情報を、このリポジトリの Actions secrets に登録します。

| Secret | 値 |
| --- | --- |
| `GH_APP_ID` | App ID（Client ID でも可） |
| `GH_APP_PRIVATE_KEY` | 秘密鍵（PEM ファイルの中身全体） |

`GH_APP_PRIVATE_KEY` には、App の設定画面の **Generate a private key** でダウンロードした `.pem` ファイルの中身を、
`-----BEGIN RSA PRIVATE KEY-----` から `-----END RSA PRIVATE KEY-----` の行まで改行も含めてすべて貼り付けます。
設定画面に表示される `SHA256:...` は鍵の識別用の値（フィンガープリント）で、秘密鍵ではありません。

App には次の Repository permissions（すべて Read and write）が必要です。

- Administration, Repository creation（リポジトリの作成）
- Contents, Workflows（テンプレートの取得、ワークフローを含むファイルの push）
- Secrets（作成先への認証情報の登録）
- Pull requests（更新 PR の作成）

App はこのリポジトリのオーナーに、**All repositories** を対象としてインストールします（これから作るリポジトリも対象に含めるため）。

Repository creation が足りないと、リポジトリの作成が `403 Rate Limit Exceeded` で失敗します（実際のレート制限ではありません）。
インストール後に権限を変えたときは、インストール先での承認も必要です。

### 認証情報の扱い

作成先のリポジトリが自分で更新 PR を作れるよう、上の 2 つの secret は作成したリポジトリにも自動で登録されます。
そのため、**作成先のどれか 1 つにでも書き込める人は、ワークフローを通じて App の全権限を使えます。**
秘密鍵を更新したときは、作成済みのリポジトリの secret も更新してください。

## リポジトリを作成する

Actions タブの **Create repository** を実行します。

- `template_type`: テンプレートの種類（`batch` または `lambda`）
- `repository_name`: 作成するリポジトリ名
- `project_name`: 省略するとリポジトリ名と同じ
- `visibility`: `private`（既定）または `public`

画面上部の **Use this template** ボタンは、このテンプレート開発用リポジトリ自体を複製します。
プロジェクトの作成には使わないでください。

途中で失敗して中身のないリポジトリが残った場合は、削除してから再実行してください。

## テンプレートを更新する

1. 開発コンテナで `template/` の中を編集し、テストを実行します。

   ```bash
   poetry run pytest
   ```

   各種類の `pyproject.toml.jinja` の依存関係を変えたときは、その種類の `poetry.lock` も作り直します（全種類まとめて作り直します）。
   テストでも、ロックファイルが古いと失敗します。

   ```bash
   scripts/lock_template.sh
   ```

2. `main` にマージした後、バージョンタグを付けて push します。

   ```bash
   git tag v0.2.0
   git push origin v0.2.0
   ```

Copier は最新のバージョンタグを参照します。**タグを付けるまで、変更は新規作成にも更新にも反映されません。**

作成したリポジトリでは、毎週月曜 0:00（JST）に `copier update --conflict inline` が動き、更新があれば PR が作られます。
Actions タブの **Copier update** から手動でも実行できます。

- コンフリクトはファイル内にマーカーとして残します。この場合、PR は `[要コンフリクト解消]` の付いた Draft になり、手元で解消してもらいます。
- `poetry.lock` は新規作成時だけコピーし、更新時は `copier update` の後に `poetry lock` で作り直します。
  `pyproject.toml` のコンフリクトや依存解決の失敗で作り直せなかった場合は、`[要 poetry lock]` の付いた Draft PR になります。
- コンフリクトマーカーが残っているか、`poetry.lock` が古い間は、作成先の CI が失敗します。
- Draft PR を作れない場合は通常の PR として作成し、タイトルと CI で気付けるようにします。個人アカウントの private リポジトリでは Draft PR を使えません（GitHub Team 以上のプランが必要です）。
一度 PR を作ったバージョンについては、PR を閉じた後も作り直しません。

手元で生成結果を確認するには、次のように実行します（`--vcs-ref HEAD` で未リリースの変更も対象になります）。

```bash
poetry run copier copy --vcs-ref HEAD --data template_type=lambda . /tmp/my-lambda
```
