"""
リアルタイムグラフ表示サーバー
- UDPでデータを受信
- WebSocketでクライアントに配信
- サンプルデータ生成機能付き
"""

# =============================================================================
# Socket.IO について
# =============================================================================
# Socket.IO は、WebSocket をベースにしたリアルタイム双方向通信ライブラリです。
#
# 主な特徴:
# - WebSocket が使えない環境では自動的にフォールバック（long-polling等）
# - 自動再接続機能
# - イベントベースの通信（emit/on パターン）
# - 名前空間（namespace）とルーム機能によるメッセージの分離
# - ブロードキャスト機能（全クライアントへの一斉送信）
#
# Flask-SocketIO:
# - FlaskアプリケーションにSocket.IO機能を統合するための拡張
# - eventlet または gevent と組み合わせて非同期処理を実現
# =============================================================================

import eventlet
# eventlet.monkey_patch() は標準ライブラリを非同期対応に書き換える
# これにより、socket、time.sleep などがノンブロッキングになる
# Socket.IO を eventlet で動作させるために必須
eventlet.monkey_patch()

import socket
import threading
import json
import time
import math
import random
from flask import Flask, render_template
# Flask-SocketIO: FlaskにSocket.IO機能を追加するための拡張ライブラリ
# SocketIO クラスをインポート
from flask_socketio import SocketIO

app = Flask(__name__)
# SECRET_KEY: セッションの署名やCSRF保護に使用される秘密鍵
# 本番環境では環境変数から取得するなど、安全な値を設定すべき
app.config['SECRET_KEY'] = 'secret!'

# =============================================================================
# SocketIO インスタンスの初期化
# =============================================================================
# 引数:
#   app: Flaskアプリケーションインスタンス
#   cors_allowed_origins: CORS（クロスオリジン）設定
#     - "*": 全てのオリジンからの接続を許可（開発用、本番では制限推奨）
#     - 特定のオリジンを指定: ["http://localhost:3000", "https://example.com"]
#
# その他の主要オプション（今回は未使用）:
#   async_mode: 非同期モード（'eventlet', 'gevent', 'threading'）
#   logger: ロギングの有効/無効
#   engineio_logger: Engine.IOレベルのロギング
#   ping_timeout: クライアントのタイムアウト秒数（デフォルト: 20秒）
#   ping_interval: ピング送信間隔（デフォルト: 25秒）
# =============================================================================
socketio = SocketIO(app, cors_allowed_origins="*")

# 設定
UDP_HOST = '0.0.0.0'
UDP_PORT = 5000
DATA_SIZE = 64

# グローバル状態
udp_thread = None
udp_running = False
sample_thread = None
sample_running = False


def udp_receiver():
    """UDPデータ受信スレッド"""
    global udp_running

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind((UDP_HOST, UDP_PORT))
    sock.settimeout(1.0)

    print(f"UDP受信開始: {UDP_HOST}:{UDP_PORT}")

    while udp_running:
        try:
            data, addr = sock.recvfrom(4096)
            # JSON形式を想定
            try:
                values = json.loads(data.decode('utf-8'))
                if isinstance(values, list):
                    # ==========================================================
                    # socketio.emit() - サーバーからクライアントへのデータ送信
                    # ==========================================================
                    # 構文: socketio.emit(event, data, room=None, namespace=None, ...)
                    #
                    # 引数:
                    #   event: イベント名（クライアント側で socket.on('event') で受信）
                    #   data: 送信するデータ（dict, list, str, int など）
                    #         自動的にJSONシリアライズされる
                    #
                    # オプション引数（今回は未使用）:
                    #   room: 特定のルームにのみ送信（デフォルト: 全クライアント）
                    #   namespace: 名前空間を指定（デフォルト: '/'）
                    #   callback: クライアントからの応答を受け取るコールバック
                    #   include_self: 送信者にも送信するか（イベントハンドラ内で使用時）
                    #
                    # 注意:
                    # - この呼び出しはブロードキャスト（全接続クライアントに送信）
                    # - イベントハンドラ外での emit は全クライアントに送信される
                    # ==========================================================
                    socketio.emit('data', {
                        'values': values[:DATA_SIZE],
                        'timestamp': time.time() * 1000
                    })
            except json.JSONDecodeError:
                # カンマ区切りテキストを試行
                try:
                    values = [float(x) for x in data.decode('utf-8').split(',')]
                    socketio.emit('data', {
                        'values': values[:DATA_SIZE],
                        'timestamp': time.time() * 1000
                    })
                except ValueError:
                    print(f"データ形式エラー: {data[:50]}")
        except socket.timeout:
            continue
        except Exception as e:
            if udp_running:
                print(f"UDP受信エラー: {e}")

    sock.close()
    print("UDP受信停止")


def sample_data_generator():
    """サンプルデータ生成スレッド"""
    global sample_running

    t = 0
    print("サンプルデータ生成開始")

    while sample_running:
        # 複数の波形を合成したサンプルデータ
        values = []
        for i in range(DATA_SIZE):
            # サイン波 + ノイズ
            value = (
                math.sin(t * 0.1 + i * 0.1) * 50 +
                math.sin(t * 0.05 + i * 0.2) * 30 +
                random.gauss(0, 5) +
                50
            )
            values.append(round(value, 2))

        socketio.emit('data', {
            'values': values,
            'timestamp': time.time() * 1000
        })

        t += 1
        time.sleep(0.1)  # 10Hz

    print("サンプルデータ生成停止")


@app.route('/')
def index():
    return render_template('index.html')


# =============================================================================
# Socket.IO イベントハンドラ
# =============================================================================
# @socketio.on(event) デコレータでイベントハンドラを登録
# クライアントが socket.emit(event, data) を送信すると、対応するハンドラが呼ばれる
#
# 組み込みイベント:
#   'connect': クライアントが接続したとき
#   'disconnect': クライアントが切断したとき
#   'message': 汎用メッセージイベント（socket.send() で送信）
#   'json': JSON形式のメッセージイベント
#
# カスタムイベント:
#   任意の文字列をイベント名として使用可能
#   例: 'start_udp', 'stop_sample', 'chat_message' など
#
# ハンドラ内での特殊機能:
#   from flask_socketio import emit, send, join_room, leave_room
#   - emit('event', data): 現在のクライアントに送信
#   - emit('event', data, broadcast=True): 全クライアントに送信
#   - join_room(room): クライアントをルームに参加させる
#   - leave_room(room): クライアントをルームから退出させる
# =============================================================================

@socketio.on('connect')
def handle_connect():
    """
    クライアント接続イベントハンドラ

    クライアントがSocket.IOサーバーに接続すると自動的に呼ばれる。
    接続時の初期化処理（認証確認、初期データ送信など）を行う場所。

    利用可能なコンテキスト情報:
      from flask import request
      - request.sid: セッションID（各接続に一意）
      - request.namespace: 接続している名前空間
      - request.args: 接続時のクエリパラメータ

    接続を拒否する場合:
      return False を返すと接続が拒否される
    """
    print('クライアント接続')


@socketio.on('disconnect')
def handle_disconnect():
    """
    クライアント切断イベントハンドラ

    クライアントがSocket.IOサーバーから切断すると自動的に呼ばれる。
    切断理由は引数で受け取れる（オプション）。

    クリーンアップ処理（セッション情報の削除など）を行う場所。

    注意:
      - ブラウザを閉じた場合
      - ネットワーク切断の場合
      - socket.disconnect() を呼んだ場合
      いずれも呼び出される
    """
    print('クライアント切断')


@socketio.on('start_udp')
def handle_start_udp():
    """
    カスタムイベント 'start_udp' のハンドラ

    クライアントが socket.emit('start_udp') を送信すると呼ばれる。
    UDP受信スレッドを開始し、全クライアントに状態を通知する。
    """
    global udp_thread, udp_running, sample_running

    # サンプルデータを停止
    sample_running = False

    if not udp_running:
        udp_running = True
        # ==========================================================
        # socketio.start_background_task() - バックグラウンドタスクの起動
        # ==========================================================
        # Socket.IOと互換性のある方法でバックグラウンドタスクを起動する。
        #
        # 引数:
        #   target: 実行する関数
        #   *args: 関数に渡す引数
        #
        # 特徴:
        #   - eventlet/gevent の場合: グリーンスレッドとして起動
        #   - threading の場合: 通常のスレッドとして起動
        #   - asyncio の場合: コルーチンとして起動
        #
        # 注意:
        #   threading.Thread() の代わりにこれを使うべき理由:
        #   - eventlet/gevent 環境では通常のスレッドが正しく動作しない
        #   - この関数は現在の非同期モードに応じた適切な方法でタスクを起動する
        # ==========================================================
        socketio.start_background_task(udp_receiver)
        # 全クライアントに状態を通知（ブロードキャスト）
        socketio.emit('status', {'udp': True, 'sample': False})


@socketio.on('stop_udp')
def handle_stop_udp():
    """
    カスタムイベント 'stop_udp' のハンドラ

    クライアントが socket.emit('stop_udp') を送信すると呼ばれる。
    UDP受信を停止し、全クライアントに状態を通知する。
    """
    global udp_running
    udp_running = False
    socketio.emit('status', {'udp': False, 'sample': sample_running})


@socketio.on('start_sample')
def handle_start_sample():
    """
    カスタムイベント 'start_sample' のハンドラ

    クライアントが socket.emit('start_sample') を送信すると呼ばれる。
    サンプルデータ生成を開始し、全クライアントに状態を通知する。
    """
    global sample_thread, sample_running, udp_running

    # UDP受信を停止
    udp_running = False

    if not sample_running:
        sample_running = True
        socketio.start_background_task(sample_data_generator)
        socketio.emit('status', {'udp': False, 'sample': True})


@socketio.on('stop_sample')
def handle_stop_sample():
    """
    カスタムイベント 'stop_sample' のハンドラ

    クライアントが socket.emit('stop_sample') を送信すると呼ばれる。
    サンプルデータ生成を停止し、全クライアントに状態を通知する。
    """
    global sample_running
    sample_running = False
    socketio.emit('status', {'udp': udp_running, 'sample': False})


if __name__ == '__main__':
    print("サーバー起動: http://localhost:8080")
    print(f"UDPポート: {UDP_PORT}")
    # ==========================================================================
    # socketio.run() - Socket.IO対応サーバーの起動
    # ==========================================================================
    # Flask標準の app.run() の代わりに使用する。
    #
    # 引数:
    #   app: Flaskアプリケーション
    #   host: バインドするホスト（'0.0.0.0' で全インターフェース）
    #   port: リッスンするポート番号
    #   debug: デバッグモード（自動リロード、詳細エラー表示）
    #
    # その他のオプション:
    #   use_reloader: コード変更時に自動再起動（debug=Trueで自動有効）
    #   log_output: ログ出力の有効/無効
    #   certfile, keyfile: SSL/TLS用の証明書（HTTPS対応）
    #
    # 動作の仕組み:
    #   1. 指定された非同期モード（eventlet/gevent/threading）のサーバーを起動
    #   2. HTTPリクエストとWebSocket接続の両方を処理
    #   3. Socket.IOプロトコルのネゴシエーション（WebSocket or Polling）を自動処理
    #
    # 注意:
    #   - 本番環境では gunicorn + eventlet/gevent ワーカーを使用推奨
    #   - 例: gunicorn --worker-class eventlet -w 1 app:app
    # ==========================================================================
    socketio.run(app, host='0.0.0.0', port=8080, debug=True)
