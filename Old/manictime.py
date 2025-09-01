#!/usr/bin/env python3
"""
ManicTime 統合データ取得・分析ツール
すべての機能を1つのファイルに統合
"""

import requests
import json
import os
import sys
import csv
import argparse
from datetime import datetime, timedelta
from collections import defaultdict
import glob
import webbrowser
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
import hashlib
import base64
import secrets
import threading
import time

# ============================================================================
# 設定
# ============================================================================

CONFIG = {
    "client_id": "W7G/nf3wip5KHVryEu5xdESsBSl4MU/p",
    "client_secret": "7TfTTLln5vDpxcasto9Ma5mah+oE2mZ3EI/EIB4tmJtApNtNFV9Dm80Nm8fgZITv",
    "redirect_uri": "http://localhost:8080/callback",
    "workspace": "uyb3rg"
}

TIMELINE_IDS = {
    "Tags": "73a775a9-cad2-4542-8111-b5c9cc6afba8",
    "ComputerUsage": "e1a106b1-1715-4d0a-82d7-ff67b60acc96",
    "Documents": "c1c63dcb-8826-429c-8e73-f6251d39a821",
    "Applications": "41206e00-038a-445a-b301-7942bc17b4cc"
}

# アプリケーションカテゴリー定義
APP_CATEGORIES = {
    "コミュニケーション": ["Discord", "Slack", "Teams", "Zoom", "Skype", "Mail", "メール"],
    "ブラウザ": ["Google Chrome", "Safari", "Firefox", "Edge", "Opera", "Brave"],
    "開発": ["Kiro", "Visual Studio Code", "Xcode", "Terminal", "Docker", "GitHub Desktop", "Sourcetree"],
    "SNS": ["X", "Twitter", "Facebook", "Instagram", "LinkedIn", "TikTok"],
    "エンターテイメント": ["YouTube", "Netflix", "Spotify", "Apple Music", "Parsec", "Steam"],
    "生産性": ["Notion", "Obsidian", "Evernote", "OneNote", "Todoist", "ManicTime"],
    "システム": ["システム設定", "アクセシビリティ", "Finder", "ストレージ", "アクティビティモニタ"],
    "ドキュメント": ["Word", "Excel", "PowerPoint", "Pages", "Numbers", "Keynote", "PDF"],
}

# ============================================================================
# 共通関数
# ============================================================================

def load_token():
    """保存されたトークンを読み込む"""
    if os.path.exists('manictime_tokens.json'):
        with open('manictime_tokens.json', 'r') as f:
            data = json.load(f)
            return data.get('tokens', {}).get('access_token')
    return None

def get_category(app_name):
    """アプリケーション名からカテゴリーを取得"""
    for category, keywords in APP_CATEGORIES.items():
        for keyword in keywords:
            if keyword.lower() in app_name.lower():
                return category
    return "その他"

def save_tokens(tokens_data):
    """トークンを保存"""
    with open('manictime_tokens.json', 'w') as f:
        json.dump({
            'tokens': tokens_data,
            'client_id': CONFIG['client_id'],
            'timestamp': time.time()
        }, f, indent=2)
    print("✅ トークンを保存しました")

def refresh_access_token():
    """リフレッシュトークンを使用してアクセストークンを更新"""
    if not os.path.exists('manictime_tokens.json'):
        return None
    
    with open('manictime_tokens.json', 'r') as f:
        data = json.load(f)
    
    refresh_token = data.get('tokens', {}).get('refresh_token')
    if not refresh_token:
        return None
    
    token_url = "https://login.manictime.com/connect/token"
    
    response = requests.post(token_url, data={
        'grant_type': 'refresh_token',
        'refresh_token': refresh_token,
        'client_id': CONFIG['client_id'],
        'client_secret': CONFIG['client_secret']
    })
    
    if response.status_code == 200:
        tokens = response.json()
        save_tokens(tokens)
        return tokens.get('access_token')
    else:
        print(f"❌ トークンの更新に失敗しました: {response.status_code}")
        return None

def authenticate():
    """OAuth認証を実行"""
    # PKCE用のコード生成
    code_verifier = base64.urlsafe_b64encode(secrets.token_bytes(32)).decode('utf-8').rstrip('=')
    code_challenge = base64.urlsafe_b64encode(
        hashlib.sha256(code_verifier.encode()).digest()
    ).decode('utf-8').rstrip('=')
    
    # 認証URL構築
    auth_url = (
        f"https://login.manictime.com/connect/authorize?"
        f"client_id={CONFIG['client_id']}&"
        f"response_type=code&"
        f"redirect_uri={CONFIG['redirect_uri']}&"
        f"scope=openid profile manictimeapi offline_access&"
        f"code_challenge={code_challenge}&"
        f"code_challenge_method=S256"
    )
    
    print("🔐 認証が必要です")
    print(f"ブラウザで以下のURLを開いてください:")
    print(auth_url)
    print("\n認証後、表示されるコードを入力してください。")
    
    # ブラウザを開く
    webbrowser.open(auth_url)
    
    # コード入力待ち
    auth_code = input("認証コードを入力: ").strip()
    
    if not auth_code:
        print("❌ 認証コードが入力されませんでした")
        return False
    
    # トークン取得
    token_url = "https://login.manictime.com/connect/token"
    
    response = requests.post(token_url, data={
        'grant_type': 'authorization_code',
        'code': auth_code,
        'redirect_uri': CONFIG['redirect_uri'],
        'client_id': CONFIG['client_id'],
        'client_secret': CONFIG['client_secret'],
        'code_verifier': code_verifier
    })
    
    if response.status_code == 200:
        tokens = response.json()
        save_tokens(tokens)
        print("✅ 認証成功！")
        return True
    else:
        print(f"❌ 認証失敗: {response.status_code}")
        print(response.text)
        return False

# ============================================================================
# データ取得
# ============================================================================

def fetch_specific_date(date_str):
    """特定の日付のデータを取得"""
    try:
        target_date = datetime.strptime(date_str, '%Y-%m-%d')
    except ValueError:
        print(f"❌ 日付形式が正しくありません: {date_str}")
        print("   正しい形式: YYYY-MM-DD (例: 2025-08-31)")
        sys.exit(1)
    
    access_token = load_token()
    if not access_token:
        print("❌ 認証トークンがありません。認証を開始します...")
        if not authenticate():
            sys.exit(1)
        access_token = load_token()
    
    api_base = f"https://cloud.manictime.com/{CONFIG['workspace']}/api"
    timeline_id = TIMELINE_IDS["Applications"]
    
    # JST で指定された日付をUTCに変換
    target_jst = target_date.replace(hour=0, minute=0, second=0, microsecond=0)
    next_day_jst = target_jst + timedelta(days=1)
    
    date_from = target_jst - timedelta(hours=9)  # JST to UTC
    date_to = next_day_jst - timedelta(hours=9) + timedelta(hours=12)  # APIの特性に対応して余裕を多く持たせる
    filter_date = target_jst.strftime('%Y-%m-%d')
    
    url = f"{api_base}/timelines/{timeline_id}/activities"
    headers = {
        'Authorization': f'Bearer {access_token}',
        'Accept': 'application/json'
    }
    params = {
        'fromTime': date_from.isoformat() + 'Z',
        'toTime': date_to.isoformat() + 'Z'
    }
    
    print(f"📊 Applications データ取得中...")
    print(f"   対象日: {filter_date}")
    
    response = requests.get(url, headers=headers, params=params)
    
    if response.status_code == 401:
        print("🔄 トークンを更新中...")
        access_token = refresh_access_token()
        if access_token:
            headers['Authorization'] = f'Bearer {access_token}'
            response = requests.get(url, headers=headers, params=params)
        else:
            print("❌ トークンの更新に失敗しました。再認証が必要です。")
            if not authenticate():
                sys.exit(1)
            access_token = load_token()
            headers['Authorization'] = f'Bearer {access_token}'
            response = requests.get(url, headers=headers, params=params)
    
    if response.status_code != 200:
        print(f"❌ エラー: {response.status_code}")
        sys.exit(1)
    
    data = response.json()
    entities = data.get('entities', [])
    activities = [e for e in entities if e.get('entityType') == 'activity']
    groups = [e for e in entities if e.get('entityType') == 'group']
    
    # グループ辞書作成
    group_dict = {}
    for g in groups:
        group_id = g.get('entityId')
        values = g.get('values', {})
        app_name = values.get('displayName') or values.get('name') or f"Unknown_{group_id}"
        group_dict[group_id] = app_name
    
    # CSV保存（時系列順、生データ）
    filename = f"applications_{filter_date.replace('-', '')}.csv"
    
    with open(filename, 'w', newline='', encoding='utf-8-sig') as csvfile:
        writer = csv.writer(csvfile)
        writer.writerow(['Name', 'Category', 'Start', 'Duration(seconds)'])
        
        actual_count = 0
        for activity in activities:
            values = activity.get('values', {})
            app_name = values.get('name')
            if not app_name:
                group_id = values.get('groupId')
                app_name = group_dict.get(group_id, f"Unknown_{group_id}")
            
            category = get_category(app_name)
            
            time_interval = values.get('timeInterval', {})
            start_str = time_interval.get('start', '')
            duration_seconds = time_interval.get('duration', 0)
            
            if start_str:
                try:
                    start_dt = datetime.fromisoformat(start_str.replace('+09:00', ''))
                    start_formatted = start_dt.strftime('%Y-%m-%d %H:%M:%S')
                    
                    # 日付フィルタ
                    if not start_formatted.startswith(filter_date):
                        continue
                    
                    writer.writerow([
                        app_name,
                        category,
                        start_formatted,
                        duration_seconds
                    ])
                    actual_count += 1
                except:
                    pass
    
    print(f"✅ CSV保存完了: {filename}")
    print(f"   アクティビティ数: {actual_count}")
    print(f"   アプリケーション数: {len(group_dict)}")
    
    return filename

def fetch_applications(days=0):
    """Applicationsデータを取得してCSV保存"""
    access_token = load_token()
    if not access_token:
        print("❌ 認証トークンがありません。認証を開始します...")
        if not authenticate():
            sys.exit(1)
        access_token = load_token()
    
    api_base = f"https://cloud.manictime.com/{CONFIG['workspace']}/api"
    timeline_id = TIMELINE_IDS["Applications"]
    
    # 日付範囲の計算
    if days == 0:  # 今日のみ
        # 現在の日本時間を取得
        now_jst = datetime.utcnow() + timedelta(hours=9)
        today_jst = now_jst.replace(hour=0, minute=0, second=0, microsecond=0)
        tomorrow_jst = today_jst + timedelta(days=1)
        
        # UTCに変換
        date_from = today_jst - timedelta(hours=9)
        # APIの挙動に対応するため余裕を持たせる（翌日の午前12時UTC）
        date_to = tomorrow_jst - timedelta(hours=9) + timedelta(hours=12)
        
        # フィルタ用の日付を保存
        filter_date = today_jst.strftime('%Y-%m-%d')
    elif days == -1:  # 昨日のみ
        now_jst = datetime.utcnow() + timedelta(hours=9)
        yesterday_jst = (now_jst - timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
        today_jst = yesterday_jst + timedelta(days=1)
        
        date_from = yesterday_jst - timedelta(hours=9)
        date_to = today_jst - timedelta(hours=9) + timedelta(hours=12)
        filter_date = yesterday_jst.strftime('%Y-%m-%d')
    else:  # 複数日
        date_to = datetime.utcnow() + timedelta(hours=12)  # 余裕を持たせる
        date_from = date_to - timedelta(days=abs(days))
        filter_date = None
    
    url = f"{api_base}/timelines/{timeline_id}/activities"
    headers = {
        'Authorization': f'Bearer {access_token}',
        'Accept': 'application/json'
    }
    params = {
        'fromTime': date_from.isoformat() + 'Z',
        'toTime': date_to.isoformat() + 'Z'
    }
    
    print(f"📊 Applications データ取得中...")
    jst_from = date_from + timedelta(hours=9)
    jst_to = date_to + timedelta(hours=9)
    
    if filter_date:
        print(f"   対象日: {filter_date} (JST)")
    else:
        print(f"   期間: {jst_from.strftime('%Y-%m-%d %H:%M')} 〜 {jst_to.strftime('%Y-%m-%d %H:%M')} (JST)")
    
    response = requests.get(url, headers=headers, params=params)
    
    if response.status_code == 401:
        # トークンの更新を試みる
        print("🔄 トークンを更新中...")
        access_token = refresh_access_token()
        if access_token:
            headers['Authorization'] = f'Bearer {access_token}'
            response = requests.get(url, headers=headers, params=params)
        else:
            print("❌ トークンの更新に失敗しました。再認証が必要です。")
            if not authenticate():
                sys.exit(1)
            access_token = load_token()
            headers['Authorization'] = f'Bearer {access_token}'
            response = requests.get(url, headers=headers, params=params)
    
    if response.status_code != 200:
        print(f"❌ エラー: {response.status_code}")
        sys.exit(1)
    
    data = response.json()
    
    # データ解析
    entities = data.get('entities', [])
    activities = [e for e in entities if e.get('entityType') == 'activity']
    groups = [e for e in entities if e.get('entityType') == 'group']
    
    # グループ辞書作成
    group_dict = {}
    for g in groups:
        group_id = g.get('entityId')
        values = g.get('values', {})
        app_name = values.get('displayName') or values.get('name') or f"Unknown_{group_id}"
        group_dict[group_id] = app_name
    
    # CSV保存（時系列順、生データ）
    filename = f"applications_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    
    with open(filename, 'w', newline='', encoding='utf-8-sig') as csvfile:
        writer = csv.writer(csvfile)
        writer.writerow(['Name', 'Category', 'Start', 'Duration(seconds)'])
        
        actual_count = 0
        # 時系列順で出力（ソートなし）
        for activity in activities:
            values = activity.get('values', {})
            app_name = values.get('name')
            if not app_name:
                group_id = values.get('groupId')
                app_name = group_dict.get(group_id, f"Unknown_{group_id}")
            
            category = get_category(app_name)
            
            time_interval = values.get('timeInterval', {})
            start_str = time_interval.get('start', '')
            duration_seconds = time_interval.get('duration', 0)
            
            if start_str:
                try:
                    start_dt = datetime.fromisoformat(start_str.replace('+09:00', ''))
                    start_formatted = start_dt.strftime('%Y-%m-%d %H:%M:%S')
                    
                    # 日付フィルタ（特定の日のみ）
                    if filter_date and not start_formatted.startswith(filter_date):
                        continue
                    
                    writer.writerow([
                        app_name,
                        category,
                        start_formatted,
                        duration_seconds
                    ])
                    actual_count += 1
                except:
                    pass
    
    print(f"✅ CSV保存完了: {filename}")
    print(f"   アクティビティ数: {actual_count}")
    print(f"   アプリケーション数: {len(group_dict)}")
    
    return filename

# ============================================================================
# 分析
# ============================================================================

def analyze(filename=None, export_stats=False):
    """CSVファイルを分析"""
    
    if not filename:
        csv_files = glob.glob('applications_*.csv')
        if not csv_files:
            print("❌ CSVファイルが見つかりません")
            sys.exit(1)
        filename = sorted(csv_files)[-1]
    
    print(f"\n📊 分析中: {filename}")
    print("=" * 60)
    
    # データ読み込み
    app_stats = defaultdict(lambda: {'count': 0, 'total_seconds': 0, 'category': ''})
    category_stats = defaultdict(lambda: {'count': 0, 'total_seconds': 0})
    total_seconds = 0
    
    with open(filename, 'r', encoding='utf-8-sig') as csvfile:
        reader = csv.DictReader(csvfile)
        for row in reader:
            # 新フォーマット（Category, Name）と旧フォーマット（Name, Category）に対応
            name = row.get('Name', '')
            category = row.get('Category', get_category(name))
            duration = int(row['Duration(seconds)'])
            
            app_stats[name]['count'] += 1
            app_stats[name]['total_seconds'] += duration
            app_stats[name]['category'] = category
            
            category_stats[category]['count'] += 1
            category_stats[category]['total_seconds'] += duration
            
            total_seconds += duration
    
    # 統計CSV出力
    if export_stats:
        # アプリケーション統計CSV（カテゴリー統計付き）
        app_filename = f"app_stats_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        with open(app_filename, 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.writer(f)
            writer.writerow(['Category', 'Application', 'Total_Seconds'])
            
            # カテゴリー、アプリケーション名でソート
            sorted_apps = sorted(app_stats.items(), key=lambda x: (x[1]['category'], x[0]))
            for app_name, stats in sorted_apps:
                seconds = stats['total_seconds']
                category = stats['category'] or get_category(app_name)
                writer.writerow([category, app_name, seconds])
            
            # 空行を追加
            writer.writerow([])
            
            # カテゴリー統計を追加
            writer.writerow(['Category_Stats', '', ''])
            writer.writerow(['Category', '', 'Total_Seconds'])
            
            # カテゴリー名でソート
            sorted_categories = sorted(category_stats.items(), key=lambda x: x[0])
            for category, stats in sorted_categories:
                writer.writerow([category, '', stats['total_seconds']])
        
        print(f"\n✅ 統計CSV出力完了:")
        print(f"   アプリケーション統計（カテゴリー統計付き）: {app_filename}")
    
    # カテゴリー別統計
    print("\n📂 カテゴリー別使用統計")
    print("-" * 60)
    
    sorted_categories = sorted(category_stats.items(), key=lambda x: x[1]['total_seconds'], reverse=True)
    
    for category, stats in sorted_categories:
        seconds = stats['total_seconds']
        percentage = (seconds / total_seconds * 100) if total_seconds > 0 else 0
        
        hours = seconds // 3600
        minutes = (seconds % 3600) // 60
        
        if hours > 0:
            time_str = f"{hours}時間{minutes:02d}分"
        else:
            time_str = f"{minutes}分{seconds % 60:02d}秒"
        
        bar = '█' * int(percentage / 2)  # 50文字で100%
        print(f"{category:15s} {time_str:12s} ({percentage:5.1f}%) {bar}")
    
    # アプリケーション別統計（上位10）
    print("\n📱 アプリケーション使用統計 (Top 10)")
    print("-" * 60)
    
    sorted_apps = sorted(app_stats.items(), key=lambda x: x[1]['total_seconds'], reverse=True)
    
    for i, (app_name, stats) in enumerate(sorted_apps[:10], 1):
        seconds = stats['total_seconds']
        count = stats['count']
        percentage = (seconds / total_seconds * 100) if total_seconds > 0 else 0
        
        hours = seconds // 3600
        minutes = (seconds % 3600) // 60
        
        if hours > 0:
            time_str = f"{hours}時間{minutes:02d}分"
        else:
            time_str = f"{minutes}分{seconds % 60:02d}秒"
        
        category = get_category(app_name)
        print(f"{i:2d}. {app_name[:30]:30s} [{category:10s}] {time_str:12s} ({percentage:5.1f}%)")
    
    # 総計
    print("-" * 60)
    total_hours = total_seconds // 3600
    total_minutes = (total_seconds % 3600) // 60
    print(f"総使用時間: {total_hours}時間{total_minutes:02d}分{total_seconds % 60:02d}秒")
    print(f"アプリケーション数: {len(app_stats)}")
    print(f"カテゴリー数: {len(category_stats)}")

# ============================================================================
# タイムライン情報
# ============================================================================

def list_timelines():
    """利用可能なタイムラインを表示"""
    access_token = load_token()
    if not access_token:
        print("❌ 認証トークンがありません")
        sys.exit(1)
    
    api_base = f"https://cloud.manictime.com/{CONFIG['workspace']}/api"
    url = f"{api_base}/timelines"
    headers = {
        'Authorization': f'Bearer {access_token}',
        'Accept': 'application/json'
    }
    
    response = requests.get(url, headers=headers)
    
    if response.status_code != 200:
        print(f"❌ エラー: {response.status_code}")
        sys.exit(1)
    
    data = response.json()
    timelines = data.get('timelines', [])
    
    print("\n📋 利用可能なタイムライン")
    print("=" * 60)
    
    for timeline in timelines:
        schema_name = timeline.get('schema', {}).get('name', 'Unknown')
        timeline_key = timeline.get('timelineKey')
        device = timeline.get('deviceDisplayName', 'Unknown')
        
        print(f"\n{schema_name}")
        print(f"  ID: {timeline_key}")
        print(f"  Device: {device}")

# ============================================================================
# メイン
# ============================================================================

def main():
    parser = argparse.ArgumentParser(description='ManicTime データ取得・分析ツール')
    parser.add_argument('command', choices=['fetch', 'analyze', 'timelines', 'auth'], 
                       help='実行コマンド (fetch: データ取得, analyze: 分析, timelines: タイムライン一覧, auth: 認証)')
    parser.add_argument('--days', type=int, default=0, 
                       help='取得日数（0=今日、-1=昨日、7=過去7日間）')
    parser.add_argument('--date', type=str,
                       help='特定の日付を指定 (YYYY-MM-DD形式)')
    parser.add_argument('--file', help='分析するCSVファイル')
    parser.add_argument('--export-stats', action='store_true',
                       help='統計をCSVファイルにエクスポート')
    
    args = parser.parse_args()
    
    if args.command == 'fetch':
        if args.date:
            # 特定の日付を指定された場合
            fetch_specific_date(args.date)
        else:
            fetch_applications(args.days)
    elif args.command == 'analyze':
        analyze(args.file, export_stats=args.export_stats)
    elif args.command == 'timelines':
        list_timelines()
    elif args.command == 'auth':
        authenticate()

if __name__ == "__main__":
    main()