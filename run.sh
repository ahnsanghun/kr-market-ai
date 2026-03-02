#!/bin/bash
# KR Market AI - 서버 실행 스크립트

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# .env 파일 확인
if [ ! -f ".env" ]; then
    echo "⚠️  .env 파일이 없습니다. .env.example을 복사하여 설정하세요:"
    echo "   cp .env.example .env"
    echo "   # API 키를 입력한 후 다시 실행하세요"
    exit 1
fi

# 가상환경 활성화
if [ -d ".venv" ]; then
    source .venv/bin/activate
    echo "✅ 가상환경 활성화"
else
    echo "❌ .venv 가상환경이 없습니다. 먼저 설치를 실행하세요:"
    echo "   python3 -m venv .venv"
    echo "   .venv/bin/pip install -r requirements.txt"
    exit 1
fi

# Flask 서버 실행
PORT="${FLASK_PORT:-5001}"
echo "🚀 KR Market AI 서버 시작..."
echo "   대시보드: http://127.0.0.1:${PORT}/app"
echo "   종료: Ctrl+C"

python flask_app.py
