# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## プロジェクト概要

リアルタイムデータ可視化システム。UDPで受信したデータをWebSocketでブラウザに配信し、Chart.jsでグラフ表示する。

## コマンド

```bash
# 仮想環境の有効化
source venv/bin/activate

# 依存関係インストール
pip install -r requirements.txt

# サーバー起動 (http://localhost:8080)
python app.py

# テスト用UDPデータ送信（別ターミナル）
python udp_sender.py --host 127.0.0.1 --port 5000 --interval 0.1
```

## アーキテクチャ

### データフロー
```
UDP送信元 (port 5000) → app.py (Flask-SocketIO) → WebSocket → ブラウザ (Chart.js)
```

### 主要コンポーネント

- **app.py**: メインサーバー
  - UDP受信スレッド (`udp_receiver`): JSON配列またはカンマ区切りテキストを受信
  - サンプルデータ生成スレッド (`sample_data_generator`): テスト用波形データを10Hzで生成
  - WebSocketイベント: `start_udp`, `stop_udp`, `start_sample`, `stop_sample`

- **templates/index.html**: フロントエンド（単一HTML、外部CDN使用）
  - Socket.IO: リアルタイム通信
  - Chart.js: 時系列グラフ（平均値、最小値、最大値の3系列）

- **udp_sender.py**: テスト用UDPクライアント

### 設定値
- UDPポート: 5000
- Webポート: 8080
- データサイズ: 64チャンネル
- サンプルレート: 10Hz
