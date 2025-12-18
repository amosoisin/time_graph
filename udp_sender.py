"""
UDPテストデータ送信スクリプト
サーバーにテストデータを送信して動作確認用
"""

import socket
import json
import time
import math
import random
import argparse

def main():
    parser = argparse.ArgumentParser(description='UDPテストデータ送信')
    parser.add_argument('--host', default='127.0.0.1', help='送信先ホスト')
    parser.add_argument('--port', type=int, default=5000, help='送信先ポート')
    parser.add_argument('--interval', type=float, default=0.1, help='送信間隔(秒)')
    parser.add_argument('--count', type=int, default=64, help='データ数')
    args = parser.parse_args()

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    print(f"UDP送信開始: {args.host}:{args.port}")
    print(f"データ数: {args.count}, 間隔: {args.interval}秒")
    print("Ctrl+Cで停止")

    t = 0
    try:
        while True:
            # サンプルデータ生成
            values = []
            for i in range(args.count):
                value = (
                    math.sin(t * 0.1 + i * 0.1) * 50 +
                    math.sin(t * 0.05 + i * 0.2) * 30 +
                    random.gauss(0, 5) +
                    50
                )
                values.append(round(value, 2))

            # JSON形式で送信
            data = json.dumps(values).encode('utf-8')
            sock.sendto(data, (args.host, args.port))

            print(f"\r送信 #{t+1}: avg={sum(values)/len(values):.2f}", end='')

            t += 1
            time.sleep(args.interval)

    except KeyboardInterrupt:
        print("\n停止しました")
    finally:
        sock.close()

if __name__ == '__main__':
    main()
