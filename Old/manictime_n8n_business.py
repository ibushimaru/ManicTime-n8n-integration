#!/usr/bin/env python3
"""
ManicTime n8n統合用スクリプト（業務時間版）
APIベースでデータ取得・JSON出力
10:00-20:00のデータのみを抽出
"""

import requests
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from collections import defaultdict
import hashlib
import base64
import secrets

# ============================================================================
# 設定
# ============================================================================

CONFIG = {
    "client_id": os.environ.get("MANICTIME_CLIENT_ID", "W7G/nf3wip5KHVryEu5xdESsBSl4MU/p"),
    "client_secret": os.environ.get("MANICTIME_CLIENT_SECRET", "7TfTTLln5vDpxcasto9Ma5mah+oE2mZ3EI/EIB4tmJtApNtNFV9Dm80Nm8fgZITv"),
    "workspace": os.environ.get("MANICTIME_WORKSPACE", "uyb3rg"),
    "redirect_uri": "http://localhost:8080/callback",
    # 業務時間設定（JST）
    "business_start_hour": int(os.environ.get("BUSINESS_START_HOUR", "10")),
    "business_end_hour": int(os.environ.get("BUSINESS_END_HOUR", "20"))
}

TIMELINE_ID = "41206e00-038a-445a-b301-7942bc17b4cc"  # Applications

# アプリケーションカテゴリー定義
APP_CATEGORIES = {
    "コミュニケーション": ["Discord", "Slack", "Teams", "Zoom", "Skype", "Mail", "メール"],
    "ブラウザ": ["Google Chrome", "Safari", "Firefox", "Edge", "Opera", "Brave"],
    "開発": ["Kiro", "Visual Studio Code", "Xcode", "Terminal", "Docker", "GitHub Desktop"],
    "SNS": ["X", "Twitter", "Facebook", "Instagram", "LinkedIn", "TikTok"],
    "エンターテイメント": ["YouTube", "Netflix", "Spotify", "Apple Music", "Parsec", "Steam"],
    "生産性": ["Notion", "Obsidian", "Evernote", "OneNote", "Todoist", "ManicTime"],
    "システム": ["システム設定", "アクセシビリティ", "Finder", "ストレージ"],
    "ドキュメント": ["Word", "Excel", "PowerPoint", "Pages", "Numbers", "Keynote", "PDF"],
}

# ============================================================================
# トークン管理
# ============================================================================

def load_token():
    """保存されたトークンを読み込む"""
    token_file = os.environ.get("TOKEN_FILE", "manictime_tokens.json")
    if os.path.exists(token_file):
        with open(token_file, 'r') as f:
            data = json.load(f)
            return data.get('tokens', {}).get('access_token')
    return None

def save_tokens(tokens_data):
    """トークンを保存"""
    token_file = os.environ.get("TOKEN_FILE", "manictime_tokens.json")
    with open(token_file, 'w') as f:
        json.dump({
            'tokens': tokens_data,
            'client_id': CONFIG['client_id'],
            'timestamp': datetime.now().isoformat()
        }, f, indent=2)

def refresh_access_token():
    """リフレッシュトークンを使用してアクセストークンを更新"""
    token_file = os.environ.get("TOKEN_FILE", "manictime_tokens.json")
    if not os.path.exists(token_file):
        return None
    
    with open(token_file, 'r') as f:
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
    return None

# ============================================================================
# ユーティリティ
# ============================================================================

def get_category(app_name):
    """アプリケーション名からカテゴリーを取得"""
    for category, keywords in APP_CATEGORIES.items():
        for keyword in keywords:
            if keyword.lower() in app_name.lower():
                return category
    return "その他"

def is_business_hours(dt_str):
    """指定された時刻が業務時間内かチェック（JST）"""
    try:
        # ISO形式の文字列をパース（例: "2025-09-01T10:30:00+09:00"）
        if '+' in dt_str:
            dt_str = dt_str.split('+')[0]  # タイムゾーン部分を除去
        
        dt = datetime.fromisoformat(dt_str)
        hour = dt.hour
        
        # 業務時間内かチェック
        return CONFIG['business_start_hour'] <= hour < CONFIG['business_end_hour']
    except:
        return False

# ============================================================================
# データ取得
# ============================================================================

def fetch_day_data(target_date, filter_business_hours=True):
    """指定日のデータを取得してJSONで返す"""
    
    access_token = load_token()
    if not access_token:
        # トークン更新を試みる
        access_token = refresh_access_token()
        if not access_token:
            return {"error": "Authentication required", "status": 401}
    
    api_base = f"https://cloud.manictime.com/{CONFIG['workspace']}/api"
    
    # target_dateがnaiveな場合はJSTとして扱う
    if target_date.tzinfo is None:
        target_jst = target_date.replace(hour=0, minute=0, second=0, microsecond=0)
    else:
        # timezoneが含まれている場合はそのまま使用
        target_jst = target_date.replace(hour=0, minute=0, second=0, microsecond=0).replace(tzinfo=None)
    next_day_jst = target_jst + timedelta(days=1)
    
    date_from = target_jst - timedelta(hours=9)  # JST to UTC
    date_to = next_day_jst - timedelta(hours=9) + timedelta(hours=12)  # API特性対応
    
    url = f"{api_base}/timelines/{TIMELINE_ID}/activities"
    headers = {
        'Authorization': f'Bearer {access_token}',
        'Accept': 'application/json'
    }
    params = {
        'fromTime': date_from.isoformat() + 'Z',
        'toTime': date_to.isoformat() + 'Z'
    }
    
    response = requests.get(url, headers=headers, params=params)
    
    if response.status_code == 401:
        # トークン更新を再試行
        access_token = refresh_access_token()
        if access_token:
            headers['Authorization'] = f'Bearer {access_token}'
            response = requests.get(url, headers=headers, params=params)
        else:
            return {"error": "Token refresh failed", "status": 401}
    
    if response.status_code != 200:
        return {"error": f"API error: {response.status_code}", "status": response.status_code}
    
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
    
    # データ処理
    result_activities = []
    filter_date = target_jst.strftime('%Y-%m-%d')
    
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
                
                # 業務時間フィルタ（有効な場合）
                if filter_business_hours and not is_business_hours(start_str):
                    continue
                
                result_activities.append({
                    "name": app_name,
                    "category": category,
                    "start": start_formatted,
                    "duration_seconds": duration_seconds
                })
            except:
                pass
    
    # 統計を計算
    app_stats = defaultdict(lambda: {'total_seconds': 0, 'count': 0})
    category_stats = defaultdict(lambda: {'total_seconds': 0, 'count': 0})
    
    for activity in result_activities:
        name = activity['name']
        category = activity['category']
        duration = activity['duration_seconds']
        
        app_stats[name]['total_seconds'] += duration
        app_stats[name]['count'] += 1
        app_stats[name]['category'] = category
        
        category_stats[category]['total_seconds'] += duration
        category_stats[category]['count'] += 1
    
    total_seconds = sum(a['duration_seconds'] for a in result_activities)
    
    return {
        "date": filter_date,
        "time_range": f"{CONFIG['business_start_hour']}:00-{CONFIG['business_end_hour']}:00",
        "total_seconds": total_seconds,
        "total_hours": round(total_seconds / 3600, 2),
        "activity_count": len(result_activities),
        "app_count": len(app_stats),
        "category_count": len(category_stats),
        "activities": result_activities,
        "app_stats": dict(app_stats),
        "category_stats": dict(category_stats)
    }

# ============================================================================
# メイン関数
# ============================================================================

def main():
    """n8n から呼び出されるメイン関数"""
    import argparse
    
    parser = argparse.ArgumentParser()
    parser.add_argument('--date', type=str, help='YYYY-MM-DD形式の日付')
    parser.add_argument('--days-ago', type=int, default=0, help='何日前のデータを取得するか')
    parser.add_argument('--output', type=str, help='出力ファイルパス')
    parser.add_argument('--all-day', action='store_true', help='終日データを取得（業務時間フィルタを無効化）')
    parser.add_argument('--start-hour', type=int, help='業務開始時間（デフォルト: 10）')
    parser.add_argument('--end-hour', type=int, help='業務終了時間（デフォルト: 20）')
    
    args = parser.parse_args()
    
    # 業務時間のカスタマイズ
    if args.start_hour:
        CONFIG['business_start_hour'] = args.start_hour
    if args.end_hour:
        CONFIG['business_end_hour'] = args.end_hour
    
    # 日付を決定
    if args.date:
        target_date = datetime.strptime(args.date, '%Y-%m-%d')
    else:
        # 日本時間で計算 (Python 3.12+ 対応)
        now_utc = datetime.now(timezone.utc)
        now_jst = now_utc + timedelta(hours=9)
        target_date = (now_jst - timedelta(days=args.days_ago)).replace(
            hour=0, minute=0, second=0, microsecond=0
        )
    
    # データ取得（業務時間フィルタの有効/無効）
    result = fetch_day_data(target_date, filter_business_hours=not args.all_day)
    
    # 出力
    if args.output:
        with open(args.output, 'w', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
    else:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    
    # エラーチェック
    if 'error' in result:
        sys.exit(1)

if __name__ == "__main__":
    main()