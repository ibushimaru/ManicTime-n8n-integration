#!/bin/bash
# ManicTime n8n実行用ラッパースクリプト

# Pythonパスを設定
export PYTHONPATH=/home/node/scripts:$PYTHONPATH

# トークンファイルのパスを設定
export TOKEN_FILE=/home/node/scripts/manictime_tokens.json

# スクリプトを実行
cd /home/node/scripts
python3 manictime_n8n.py "$@"