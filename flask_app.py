#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
KR Market AI Stock Analysis System
Flask 메인 서버 (5001포트)
"""
import os
import json
import threading
import traceback
from datetime import datetime
from flask import Flask, render_template, jsonify, request

import pandas as pd
import numpy as np
import yfinance as yf

from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)

# ─────────────────────────────────────────────
# 파일 경로 상수
# ─────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
KR_AI_ANALYSIS_FILE = os.path.join(BASE_DIR, 'kr_market', 'data', 'kr_ai_analysis.json')
KR_SIGNALS_FILE = os.path.join(BASE_DIR, 'kr_market', 'signals_log.csv')
KR_STOCKS_FILE = os.path.join(BASE_DIR, 'kr_market', 'korean_stocks_list.csv')
KR_HISTORY_DIR = os.path.join(BASE_DIR, 'kr_market', 'data', 'history')


# ─────────────────────────────────────────────
# 백그라운드 가격 스케줄러
# ─────────────────────────────────────────────
def start_kr_price_scheduler():
    """실시간 가격 업데이트 데몬 스레드"""
    import time

    def _run_scheduler():
        print("⏰ KR Price Scheduler started (5min interval, 10s stagger)")
        while True:
            try:
                if not os.path.exists(KR_AI_ANALYSIS_FILE):
                    time.sleep(60)
                    continue

                with open(KR_AI_ANALYSIS_FILE, 'r', encoding='utf-8') as f:
                    data = json.load(f)

                signals = data.get('signals', [])
                if not signals:
                    time.sleep(300)
                    continue

                updated_count = 0
                for signal in signals:
                    ticker = signal.get('ticker')
                    if not ticker:
                        continue

                    try:
                        from kr_market.kr_ai_analyzer import fetch_current_price
                        current_price = fetch_current_price(ticker)

                        if current_price > 0:
                            entry = signal.get('entry_price', 0)
                            signal['current_price'] = current_price
                            if entry > 0:
                                signal['return_pct'] = round(
                                    ((current_price - entry) / entry) * 100, 2
                                )

                            with open(KR_AI_ANALYSIS_FILE, 'w', encoding='utf-8') as f:
                                json.dump(data, f, ensure_ascii=False, indent=2)

                            print(f"🔄 Updated {signal.get('name')} ({ticker}): {current_price}")
                            updated_count += 1

                    except Exception as e:
                        print(f"Price update error for {ticker}: {e}")

                    time.sleep(10)

                print(f"✅ 5-min price update done ({updated_count} updated)")
                time.sleep(300)

            except Exception as e:
                print(f"Scheduler error: {e}")
                time.sleep(60)

    thread = threading.Thread(target=_run_scheduler, daemon=True)
    thread.start()


# ─────────────────────────────────────────────
# 유틸 함수
# ─────────────────────────────────────────────
def _load_stock_names():
    """종목명/시장 딕셔너리 로드"""
    names, markets = {}, {}
    if os.path.exists(KR_STOCKS_FILE):
        df = pd.read_csv(KR_STOCKS_FILE, encoding='utf-8-sig', dtype={'ticker': str})
        df['ticker'] = df['ticker'].astype(str).str.zfill(6)
        names = dict(zip(df['ticker'], df['name']))
        markets = dict(zip(df['ticker'], df['market']))
    return names, markets


def _filter_and_score_signals(df: pd.DataFrame) -> list:
    """VCP 필터링 및 점수 계산"""
    today = datetime.now().strftime('%Y-%m-%d')
    signals = []

    for _, row in df.iterrows():
        score = float(row['score']) if pd.notna(row['score']) else 0
        contraction = float(row['contraction_ratio']) if pd.notna(row['contraction_ratio']) else 1
        foreign_5d = int(row['foreign_5d']) if pd.notna(row['foreign_5d']) else 0
        inst_5d = int(row['inst_5d']) if pd.notna(row['inst_5d']) else 0
        signal_date = row.get('signal_date', '')

        if contraction > 0.8:
            continue
        if foreign_5d < 0 and inst_5d < 0:
            continue
        if score < 50:
            continue

        contraction_score = (1 - contraction) * 100
        supply_score = min((foreign_5d + inst_5d) / 100000, 30)
        today_bonus = 10 if signal_date == today else 0
        final_score = (score * 0.4) + (contraction_score * 0.3) + (supply_score * 0.2 * 10) + today_bonus

        signals.append({
            'ticker': row['ticker'],
            'score': round(score, 1),
            'contraction_ratio': round(contraction, 2),
            'foreign_5d': foreign_5d,
            'inst_5d': inst_5d,
            'entry_price': round(float(row['entry_price']), 0) if pd.notna(row['entry_price']) else 0,
            'status': row.get('status', 'OPEN'),
            'signal_date': signal_date,
            'final_score': round(final_score, 1)
        })

    return signals


# ─────────────────────────────────────────────
# 페이지 라우트
# ─────────────────────────────────────────────
@app.route('/')
def home():
    return render_template('index.html')


@app.route('/app')
def dashboard():
    return render_template('dashboard.html')


# ─────────────────────────────────────────────
# KR Market API
# ─────────────────────────────────────────────
@app.route('/api/kr/signals')
def get_kr_signals():
    """VCP + 외인매집 시그널 Top 20"""
    try:
        if not os.path.exists(KR_SIGNALS_FILE):
            return jsonify({
                'signals': [],
                'count': 0,
                'message': '시그널 로그가 없습니다. 먼저 스캔을 실행하세요.'
            })

        df = pd.read_csv(KR_SIGNALS_FILE, encoding='utf-8-sig')
        df['ticker'] = df['ticker'].astype(str).str.zfill(6)

        stock_names, stock_markets = _load_stock_names()

        open_signals = df[df['status'] == 'OPEN'].copy()
        signals = _filter_and_score_signals(open_signals)

        # final_score 기준 정렬 후 Top 20
        signals_sorted = sorted(signals, key=lambda x: x['final_score'], reverse=True)[:20]

        # 종목명/시장 추가
        for sig in signals_sorted:
            sig['name'] = stock_names.get(sig['ticker'], '')
            sig['market'] = stock_markets.get(sig['ticker'], '')

        # 현재가 조회 (yfinance 배치 - MultiIndex 대응)
        if signals_sorted:
            tickers = [s['ticker'] for s in signals_sorted]
            yahoo_tickers = [f"{t}.KS" for t in tickers]

            current_prices = {}
            try:
                data = yf.download(yahoo_tickers, period='1d', progress=False)
                if not data.empty:
                    close_data = data['Close']
                    # MultiIndex: close_data is DataFrame with ticker columns
                    if isinstance(close_data, pd.DataFrame):
                        for orig, yf_t in zip(tickers, yahoo_tickers):
                            if yf_t in close_data.columns:
                                val = close_data[yf_t].dropna()
                                if not val.empty:
                                    current_prices[orig] = float(val.iloc[-1])
                    else:
                        # Single ticker: close_data is Series
                        if yahoo_tickers and not close_data.empty:
                            val = close_data.dropna()
                            if not val.empty:
                                current_prices[tickers[0]] = float(val.iloc[-1])
            except Exception as e:
                print(f"Batch price fetch error: {e}")

            for sig in signals_sorted:
                entry = sig['entry_price']
                curr = current_prices.get(sig['ticker'], entry)
                sig['current_price'] = round(curr, 0)
                if entry > 0 and curr > 0:
                    sig['return_pct'] = round(((curr - entry) / entry) * 100, 2)
                else:
                    sig['return_pct'] = 0

        return jsonify({
            'signals': signals_sorted,
            'count': len(signals_sorted),
            'total_filtered': len(signals),
            'generated_at': datetime.now().isoformat()
        })

    except Exception as e:
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


@app.route('/api/kr/ai-analysis')
def kr_ai_analysis():
    """KR VCP Top 10 AI 매수/매도 분석"""
    try:
        from kr_market.kr_ai_analyzer import generate_ai_recommendations

        if not os.path.exists(KR_SIGNALS_FILE):
            return jsonify({'error': 'signals_log.csv not found'}), 404

        df = pd.read_csv(KR_SIGNALS_FILE, encoding='utf-8-sig')
        df['ticker'] = df['ticker'].astype(str).str.zfill(6)

        open_signals = df[df['status'] == 'OPEN']
        if open_signals.empty:
            return jsonify({'error': 'No open signals'}), 404

        latest_signal_date = open_signals['signal_date'].max()

        force_refresh = request.args.get('refresh', 'false').lower() == 'true'

        # 캐시 확인
        if not force_refresh and os.path.exists(KR_AI_ANALYSIS_FILE):
            try:
                with open(KR_AI_ANALYSIS_FILE, 'r', encoding='utf-8') as f:
                    cached_data = json.load(f)

                if cached_data.get('signal_date') == latest_signal_date:
                    print(f"✅ Using cached AI analysis for {latest_signal_date}")
                    return jsonify(cached_data)
            except Exception as e:
                print(f"Cache load error: {e}")

        print(f"🔄 Generating new AI analysis for {latest_signal_date}...")

        stock_names, stock_markets = _load_stock_names()

        signals = _filter_and_score_signals(open_signals)

        # Top 10
        top10 = sorted(signals, key=lambda x: x['final_score'], reverse=True)[:10]

        for sig in top10:
            sig['name'] = stock_names.get(sig['ticker'], '')
            sig['market'] = stock_markets.get(sig['ticker'], '')

        result = generate_ai_recommendations(top10)
        result['signal_date'] = latest_signal_date

        # 저장
        os.makedirs(os.path.dirname(KR_AI_ANALYSIS_FILE), exist_ok=True)

        with open(KR_AI_ANALYSIS_FILE, 'w', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False, indent=2)

        os.makedirs(KR_HISTORY_DIR, exist_ok=True)
        history_file = os.path.join(KR_HISTORY_DIR, f"kr_ai_analysis_{latest_signal_date}.json")
        with open(history_file, 'w', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False, indent=2)

        print(f"✅ AI analysis saved")

        return jsonify(result)

    except Exception as e:
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


@app.route('/api/kr/ai-history-dates')
def get_kr_ai_history_dates():
    """AI 분석 히스토리 날짜 목록"""
    try:
        if not os.path.exists(KR_HISTORY_DIR):
            return jsonify({'dates': []})

        dates = []
        for filename in os.listdir(KR_HISTORY_DIR):
            if filename.startswith('kr_ai_analysis_') and filename.endswith('.json'):
                date = filename.replace('kr_ai_analysis_', '').replace('.json', '')
                dates.append(date)

        dates.sort(reverse=True)

        return jsonify({
            'dates': dates,
            'count': len(dates)
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/kr/ai-history/<date>')
def get_kr_ai_history(date):
    """특정 날짜 AI 분석 히스토리"""
    try:
        history_file = os.path.join(KR_HISTORY_DIR, f'kr_ai_analysis_{date}.json')

        if not os.path.exists(history_file):
            return jsonify({'error': f'No analysis found for {date}'}), 404

        with open(history_file, 'r', encoding='utf-8') as f:
            data = json.load(f)

        return jsonify(data)

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/kr/cumulative-return')
def get_kr_cumulative_return():
    """누적 수익률 계산"""
    try:
        if not os.path.exists(KR_SIGNALS_FILE):
            return jsonify({'error': 'No signals file'}), 404

        df = pd.read_csv(KR_SIGNALS_FILE, encoding='utf-8-sig')
        df['ticker'] = df['ticker'].astype(str).str.zfill(6)

        open_signals = df[df['status'] == 'OPEN']

        returns = []
        for _, row in open_signals.iterrows():
            entry = row['entry_price']
            ticker = row['ticker']

            try:
                from kr_market.kr_ai_analyzer import fetch_current_price
                current = fetch_current_price(ticker)
                if current > 0 and entry > 0:
                    ret = ((current - entry) / entry) * 100
                    returns.append({
                        'ticker': ticker,
                        'return_pct': round(ret, 2)
                    })
            except Exception:
                pass

        if returns:
            avg_return = sum(r['return_pct'] for r in returns) / len(returns)
            winners = len([r for r in returns if r['return_pct'] > 0])
            losers = len([r for r in returns if r['return_pct'] <= 0])
            win_rate = (winners / len(returns)) * 100
        else:
            avg_return = win_rate = 0
            winners = losers = 0

        return jsonify({
            'cumulative_return': round(avg_return, 2),
            'win_rate': round(win_rate, 1),
            'winners': winners,
            'losers': losers,
            'total_positions': len(returns),
            'positions': returns
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/kr/performance')
def get_kr_performance():
    """시그널 성과 메트릭"""
    try:
        from kr_market.signal_tracker import SignalTracker

        data_dir = os.path.join(BASE_DIR, 'kr_market')
        tracker = SignalTracker(data_dir=data_dir)
        report = tracker.get_performance_report()

        return jsonify(report)

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/kr/market-gate')
def get_kr_market_gate():
    """시장 상태 게이트"""
    try:
        from kr_market.market_gate import get_market_status

        status = get_market_status()

        return jsonify({
            'status': status.get('status', 'UNKNOWN'),
            'kospi': status.get('kospi', {}),
            'kosdaq': status.get('kosdaq', {}),
            'usd_krw': status.get('usd_krw', 0),
            'foreign_net': status.get('foreign_net', 0),
            'gate_score': status.get('gate_score', 0),
            'recommendation': status.get('recommendation', ''),
            'reasons': status.get('reasons', []),
            'sectors': status.get('sectors', []),
            'generated_at': datetime.now().isoformat()
        })

    except Exception as e:
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


@app.route('/api/kr/stock-chart/<ticker>')
def get_kr_stock_chart(ticker):
    """개별 종목 차트 데이터"""
    try:
        ticker = ticker.zfill(6)
        yahoo_ticker = f"{ticker}.KS"

        data = yf.download(yahoo_ticker, period='6mo', progress=False)

        if data.empty:
            yahoo_ticker = f"{ticker}.KQ"
            data = yf.download(yahoo_ticker, period='6mo', progress=False)

        if data.empty:
            return jsonify({'error': 'No data found'}), 404

        # yfinance MultiIndex 처리
        if isinstance(data.columns, pd.MultiIndex):
            data.columns = data.columns.get_level_values(0)

        chart_data = []
        for date, row in data.iterrows():
            try:
                chart_data.append({
                    'date': date.strftime('%Y-%m-%d'),
                    'open': round(float(row['Open']), 0),
                    'high': round(float(row['High']), 0),
                    'low': round(float(row['Low']), 0),
                    'close': round(float(row['Close']), 0),
                    'volume': int(row['Volume'])
                })
            except Exception:
                pass

        return jsonify({
            'ticker': ticker,
            'chart': chart_data,
            'count': len(chart_data)
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/kr/ai-summary/<ticker>')
def get_kr_ai_summary(ticker):
    """개별 종목 AI 요약"""
    try:
        ticker = ticker.zfill(6)

        # 캐시에서 해당 종목 찾기
        if os.path.exists(KR_AI_ANALYSIS_FILE):
            with open(KR_AI_ANALYSIS_FILE, 'r', encoding='utf-8') as f:
                data = json.load(f)

            for signal in data.get('signals', []):
                if signal.get('ticker') == ticker:
                    return jsonify(signal)

        return jsonify({'error': 'No AI analysis found for ticker', 'ticker': ticker}), 404

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/kr/market-status')
def get_kr_market_status():
    """시장 개장/마감 상태"""
    try:
        now = datetime.now()
        is_weekday = now.weekday() < 5
        market_open = is_weekday and 9 <= now.hour < 15 or (now.hour == 15 and now.minute < 30)

        return jsonify({
            'is_open': market_open,
            'time': now.strftime('%H:%M:%S'),
            'date': now.strftime('%Y-%m-%d'),
            'is_weekday': is_weekday
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/kr/scan', methods=['POST'])
def run_kr_scan():
    """VCP 스캔 실행"""
    try:
        from kr_market.signal_tracker import SignalTracker

        data_dir = os.path.join(BASE_DIR, 'kr_market')
        tracker = SignalTracker(data_dir=data_dir)
        signals = tracker.scan_today_signals()

        return jsonify({
            'status': 'success',
            'signals_found': len(signals),
            'generated_at': datetime.now().isoformat()
        })

    except Exception as e:
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


@app.route('/api/kr/backtest')
def get_kr_backtest():
    """백테스트 결과 조회"""
    try:
        backtest_file = os.path.join(BASE_DIR, 'kr_market', 'backtest_results.csv')

        if not os.path.exists(backtest_file):
            # 시그널 로그로 간단한 백테스트 계산
            if not os.path.exists(KR_SIGNALS_FILE):
                return jsonify({'error': 'No data available'}), 404

            df = pd.read_csv(KR_SIGNALS_FILE, encoding='utf-8-sig')
            closed = df[df['status'] == 'CLOSED']

            if closed.empty:
                return jsonify({
                    'message': '청산된 시그널 없음. 백테스트 데이터 부족.',
                    'total_signals': len(df)
                })

            wins = closed[closed['return_pct'] > 0]
            losses = closed[closed['return_pct'] <= 0]

            return jsonify({
                'total_trades': len(closed),
                'win_rate': round(len(wins) / len(closed) * 100, 1),
                'avg_return': round(closed['return_pct'].mean(), 2),
                'total_return': round(closed['return_pct'].sum(), 2),
                'best_trade': round(closed['return_pct'].max(), 2) if len(closed) > 0 else 0,
                'worst_trade': round(closed['return_pct'].min(), 2) if len(closed) > 0 else 0,
                'trades': closed[['ticker', 'signal_date', 'entry_price', 'exit_price', 'return_pct', 'hold_days']].to_dict('records')
            })

        df = pd.read_csv(backtest_file, encoding='utf-8-sig')
        return jsonify({
            'total_trades': len(df),
            'results': df.to_dict('records')
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/kr/stocks')
def get_kr_stocks():
    """한국 주식 목록"""
    try:
        if not os.path.exists(KR_STOCKS_FILE):
            return jsonify({'stocks': [], 'count': 0})

        df = pd.read_csv(KR_STOCKS_FILE, encoding='utf-8-sig', dtype={'ticker': str})
        df['ticker'] = df['ticker'].astype(str).str.zfill(6)

        market = request.args.get('market', '')
        search = request.args.get('q', '')

        if market:
            df = df[df['market'].str.upper() == market.upper()]

        if search:
            mask = (
                df['name'].str.contains(search, na=False) |
                df['ticker'].str.contains(search, na=False)
            )
            df = df[mask]

        return jsonify({
            'stocks': df.to_dict('records'),
            'count': len(df)
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/kr/setup', methods=['POST'])
def run_setup():
    """초기 데이터 설정 (데모 데이터 생성)"""
    try:
        import subprocess
        import sys

        venv_python = os.path.join(BASE_DIR, '.venv', 'bin', 'python')
        python_bin = venv_python if os.path.exists(venv_python) else sys.executable

        script = os.path.join(BASE_DIR, 'kr_market', 'scripts', 'create_demo_data.py')
        result = subprocess.run(
            [python_bin, script],
            capture_output=True,
            text=True,
            timeout=60,
            cwd=BASE_DIR
        )

        if result.returncode == 0:
            return jsonify({
                'status': 'success',
                'message': '데모 데이터 생성 완료',
                'output': result.stdout
            })
        else:
            return jsonify({
                'status': 'error',
                'message': result.stderr
            }), 500

    except Exception as e:
        return jsonify({'error': str(e)}), 500


# ─────────────────────────────────────────────
# 오류 핸들러
# ─────────────────────────────────────────────
@app.errorhandler(404)
def not_found(e):
    return jsonify({'error': 'Endpoint not found'}), 404


@app.errorhandler(500)
def internal_error(e):
    return jsonify({'error': 'Internal server error', 'details': str(e)}), 500


# ─────────────────────────────────────────────
# 서버 시작
# ─────────────────────────────────────────────
if __name__ == '__main__':
    port = int(os.getenv('FLASK_PORT', 5001))
    debug = os.getenv('FLASK_DEBUG', 'true').lower() == 'true'

    # 백그라운드 스케줄러 시작
    start_kr_price_scheduler()

    print(f"🚀 KR Market AI Server starting on port {port}...")
    print(f"   Dashboard: http://127.0.0.1:{port}/app")

    app.run(debug=debug, host='127.0.0.1', port=port)
