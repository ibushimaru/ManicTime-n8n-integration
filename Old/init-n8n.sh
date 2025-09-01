#!/bin/sh
# n8n初期化スクリプト - Python環境セットアップ

echo "Setting up Python environment for n8n..."

# 既にPythonがインストールされているかチェック
if ! command -v python3 &> /dev/null; then
    echo "Installing Python and dependencies..."
    
    # root権限で実行されていることを前提
    apk add --no-cache python3 py3-pip bash py3-requests py3-dateutil
    
    # 追加のPythonパッケージが必要な場合
    if [ -f /home/node/scripts/requirements.txt ]; then
        pip3 install --no-cache-dir --break-system-packages -r /home/node/scripts/requirements.txt || true
    fi
    
    echo "Python setup completed!"
else
    echo "Python already installed, skipping setup..."
fi

# スクリプトの実行権限を確認
if [ -f /home/node/scripts/run_manictime.sh ]; then
    chmod +x /home/node/scripts/run_manictime.sh
fi

echo "n8n custom initialization completed!"