# ManicTime n8n 日報自動生成システム

ManicTimeのPC利用データから業務時間の日報を自動生成し、GitHubに保存するシステム

## 概要

- **ManicTime Cloud API**からPC利用データを取得
- **業務時間**のデータを抽出（デフォルト: 10:00-20:00）
- **Gemini AI**で日報を自動生成
- **GitHub**に日報とJSONデータを自動保存

## 必要な準備

### 1. ManicTime Cloud設定

1. [ManicTime Cloud](https://cloud.manictime.com/)にログイン
2. Settings → Applications → Register new application
3. 以下を設定:
   - Application name: `n8n Integration`
   - Redirect URI: `http://localhost:8080/callback`
   - Grant types: Authorization Code + PKCE
4. Client IDとClient Secretを保存

詳細は[公式APIドキュメント](https://docs.manictime.com/server/api/cloud-authentication)を参照

### 2. 認証トークンの取得

```bash
# トークンテンプレートをコピー
cp manictime_tokens.json.template manictime_tokens.json

# ManicTime Cloudで認証を実行してトークンを取得
# 詳細: https://github.com/manictime/manictime-api-client
```

### 3. n8n設定

#### n8nのインストールと起動

```bash
# npmでインストール（推奨）
npm install -g n8n

# 起動
n8n start

# またはDockerを使用
docker run -it --rm \
  --name n8n \
  -p 5678:5678 \
  -v ~/.n8n:/home/node/.n8n \
  -v $(pwd):/home/node/scripts \
  n8nio/n8n
```

#### ワークフローのインポート

1. http://localhost:5678 にアクセス
2. 新規ワークフローを作成
3. `n8n-workflow-complete-with-filter.json`をインポート
4. 以下のノードを設定:
   - **Execute Command**: Pythonスクリプトのパスを調整
   - **GitHub nodes**: OAuth2認証を設定
   - **Gemini**: APIキーを設定

### 4. GitHub設定

#### リポジトリ構造の作成

```bash
# 日報保存用リポジトリを作成（例：ManicTime-DailyReport）
# 以下の構造を作成:
DailyReports/
├── reports/     # 日報マークダウン
└── data/        # 生データJSON
```

#### GitHub OAuth設定

1. GitHub Settings → Developer settings → OAuth Apps
2. New OAuth Appを作成
3. n8nでOAuth2認証を設定

## 使用方法

### コマンドラインテスト

```bash
# 本日の業務時間データ取得
python3 manictime_n8n.py --days-ago 0 --start-hour 10 --end-hour 20

# 昨日のデータ取得
python3 manictime_n8n.py --days-ago 1 --start-hour 10 --end-hour 20

# 特定日のデータ取得
python3 manictime_n8n.py --date 2025-09-01 --start-hour 10 --end-hour 20

# 全日データ（フィルタなし）
python3 manictime_n8n.py --days-ago 0
```

### n8n自動実行

- 毎日23:56に自動実行（Cronノード）
- 業務時間のデータを処理
- 日報とJSONデータをGitHubに保存

## ファイル説明

| ファイル | 説明 |
|---------|------|
| `manictime_n8n.py` | ManicTimeデータ取得スクリプト |
| `n8n-workflow-complete-with-filter.json` | n8nワークフロー定義 |
| `manictime_tokens.json.template` | 認証トークンのテンプレート |

## カスタマイズ

### 業務時間の変更

Execute Commandノードのコマンドを編集:

```bash
# 9-18時のデータ
--start-hour 9 --end-hour 18

# 13-22時のデータ（午後シフト）
--start-hour 13 --end-hour 22
```

### 日報テンプレートの変更

AI Agentノードのプロンプトを編集して、日報の形式をカスタマイズ可能

## トラブルシューティング

### 認証エラー

```bash
# トークンファイルの存在確認
ls -la manictime_tokens.json

# トークンの再取得（ManicTime API Clientを使用）
# https://github.com/manictime/manictime-api-client
```

### データが取得できない

```bash
# 手動でスクリプトを実行してエラー確認
python3 manictime_n8n.py --days-ago 0 --start-hour 10 --end-hour 20
```

### GitHubエラー

- リポジトリの存在確認
- DailyReports/reports/とDailyReports/data/フォルダの作成確認
- OAuth2認証の再設定

## セキュリティ注意事項

⚠️ **重要**: `manictime_tokens.json`は機密情報を含むため、絶対にGitHubにアップロードしないでください。`.gitignore`に含まれていることを確認してください。

## ライセンス

Private Project

## 作者

[@ibushimaru](https://github.com/ibushimaru)