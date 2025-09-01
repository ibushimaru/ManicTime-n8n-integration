#!/bin/bash

# GitHubリポジトリ初期設定スクリプト
# 使用前に YOUR_USERNAME を自分のGitHubユーザー名に変更してください

GITHUB_USER="ibushimaru"
REPO_NAME="ManicTime-DailyReport"

echo "📁 リポジトリをローカルに作成..."
mkdir -p ~/Desktop/$REPO_NAME
cd ~/Desktop/$REPO_NAME

echo "📝 初期ファイルを作成..."

# README.md
cat > README.md << 'EOF'
# ManicTime Daily Reports

このリポジトリは、ManicTimeで収集したPC利用データを基に、AIが生成した日報を自動保存します。

## 構造

```
.
├── DailyReports/
│   ├── reports/       # AI生成の日報（Markdown形式）
│   │   └── 2025-09-01.md
│   └── data/          # ManicTime生データ（JSON形式）
│       └── 2025-09-01.json
└── README.md
```

## 自動生成

- 毎日 23:56 に n8n ワークフローが実行
- ManicTime データを取得・解析
- Google Gemini AI が日報を生成
- GitHub に自動コミット

## プライバシー

このリポジトリには個人の活動データが含まれるため、プライベートリポジトリとして管理することを推奨します。
EOF

# ディレクトリ構造を作成
mkdir -p DailyReports/reports
mkdir -p DailyReports/data

# .gitignore
cat > .gitignore << 'EOF'
.DS_Store
*.log
*.tmp
EOF

# プレースホルダーファイル
echo "# Daily Reports" > DailyReports/reports/.gitkeep
echo "# Data Backup" > DailyReports/data/.gitkeep

echo "🔧 Git初期化..."
git init
git add .
git commit -m "Initial commit: Setup ManicTime Daily Report repository"

echo "🌐 GitHubにプッシュ..."
echo ""
echo "次の手順を実行してください："
echo ""
echo "1. GitHubで新しいリポジトリを作成:"
echo "   https://github.com/new"
echo "   - Repository name: $REPO_NAME"
echo "   - Private にチェック（推奨）"
echo "   - 'Create repository' をクリック"
echo ""
echo "2. 作成後、以下のコマンドを実行:"
echo ""
echo "git remote add origin https://github.com/$GITHUB_USER/$REPO_NAME.git"
echo "git branch -M main"
echo "git push -u origin main"
echo ""
echo "3. n8nワークフローの設定を更新:"
echo "   - Repository Owner: $GITHUB_USER"
echo "   - Repository Name: $REPO_NAME"