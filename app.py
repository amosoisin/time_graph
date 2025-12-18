"""
リアルタイムグラフ表示サーバー
- UDPでデータを受信
- WebSocketでクライアントに配信
- サンプルデータ生成機能付き
"""

import socket
import threading
import json
import time
import math
import random
from flask import Flask, render_template
from flask_socketio import SocketIO

app = Flask(__name__)
app.config['SECRET_KEY'] = 'secret!'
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


@socketio.on('connect')
def handle_connect():
    print('クライアント接続')


@socketio.on('disconnect')
def handle_disconnect():
    print('クライアント切断')


@socketio.on('start_udp')
def handle_start_udp():
    """UDP受信開始"""
    global udp_thread, udp_running, sample_running

    # サンプルデータを停止
    sample_running = False

    if not udp_running:
        udp_running = True
        udp_thread = threading.Thread(target=udp_receiver, daemon=True)
        udp_thread.start()
        socketio.emit('status', {'udp': True, 'sample': False})


@socketio.on('stop_udp')
def handle_stop_udp():
    """UDP受信停止"""
    global udp_running
    udp_running = False
    socketio.emit('status', {'udp': False, 'sample': sample_running})


@socketio.on('start_sample')
def handle_start_sample():
    """サンプルデータ生成開始"""
    global sample_thread, sample_running, udp_running

    # UDP受信を停止
    udp_running = False

    if not sample_running:
        sample_running = True
        sample_thread = threading.Thread(target=sample_data_generator, daemon=True)
        sample_thread.start()
        socketio.emit('status', {'udp': False, 'sample': True})


@socketio.on('stop_sample')
def handle_stop_sample():
    """サンプルデータ生成停止"""
    global sample_running
    sample_running = False
    socketio.emit('status', {'udp': udp_running, 'sample': False})


if __name__ == '__main__':
    print("サーバー起動: http://localhost:8080")
    print(f"UDPポート: {UDP_PORT}")
    socketio.run(app, host='0.0.0.0', port=8080, debug=True)
