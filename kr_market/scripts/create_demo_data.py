#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Demo Data Creator
테스트용 샘플 데이터 생성 스크립트
(실제 운영 시에는 create_complete_daily_prices.py 사용)
"""
import os
import sys
import json
import pandas as pd
import numpy as np
from datetime import datetime, timedelta

# 상위 디렉토리 추가
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.dirname(SCRIPT_DIR)


def generate_price_series(base_price: float, days: int = 60, trend: float = 0.001) -> pd.DataFrame:
    """주가 시리즈 생성 (VCP 패턴 포함)"""
    np.random.seed(abs(int(base_price)) % 1000)

    prices = [base_price]
    for i in range(days - 1):
        # 변동성이 점차 줄어드는 VCP 패턴
        volatility = 0.02 * (1 - i / days * 0.5)
        change = np.random.normal(trend, volatility)
        prices.append(prices[-1] * (1 + change))

    dates = pd.date_range(end=datetime.now(), periods=days, freq='B')

    df = pd.DataFrame({
        'date': dates,
        'close': [round(p, 0) for p in prices],
        'volume': [int(np.random.uniform(100000, 2000000)) for _ in range(days)]
    })

    # high, low 추가
    df['high'] = df['close'] * np.random.uniform(1.001, 1.015, days)
    df['low'] = df['close'] * np.random.uniform(0.985, 0.999, days)
    df['open'] = df['close'] * np.random.uniform(0.995, 1.005, days)

    return df


def create_demo_stock_list():
    """데모 주식 목록"""
    stocks = [
        {'ticker': '005930', 'name': '삼성전자', 'market': 'KOSPI'},
        {'ticker': '000660', 'name': 'SK하이닉스', 'market': 'KOSPI'},
        {'ticker': '035420', 'name': 'NAVER', 'market': 'KOSPI'},
        {'ticker': '051910', 'name': 'LG화학', 'market': 'KOSPI'},
        {'ticker': '006400', 'name': '삼성SDI', 'market': 'KOSPI'},
        {'ticker': '035720', 'name': '카카오', 'market': 'KOSPI'},
        {'ticker': '207940', 'name': '삼성바이오로직스', 'market': 'KOSPI'},
        {'ticker': '000270', 'name': '기아', 'market': 'KOSPI'},
        {'ticker': '005380', 'name': '현대차', 'market': 'KOSPI'},
        {'ticker': '028260', 'name': '삼성물산', 'market': 'KOSPI'},
        {'ticker': '123410', 'name': '코리아에프티', 'market': 'KOSDAQ'},
        {'ticker': '196170', 'name': '알테오젠', 'market': 'KOSDAQ'},
        {'ticker': '041510', 'name': 'SM엔터테인먼트', 'market': 'KOSDAQ'},
        {'ticker': '263750', 'name': '펄어비스', 'market': 'KOSDAQ'},
        {'ticker': '086520', 'name': '에코프로', 'market': 'KOSDAQ'},
    ]
    return pd.DataFrame(stocks)


def create_demo_signals():
    """데모 시그널 데이터"""
    today = datetime.now().strftime('%Y-%m-%d')
    yesterday = (datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d')

    signals = [
        {
            'signal_date': today,
            'ticker': '005930',
            'foreign_5d': 1500000,
            'inst_5d': 800000,
            'score': 82.5,
            'contraction_ratio': 0.45,
            'entry_price': 72000,
            'status': 'OPEN',
            'exit_price': None,
            'exit_date': None,
            'return_pct': None,
            'hold_days': 0
        },
        {
            'signal_date': today,
            'ticker': '000660',
            'foreign_5d': 920000,
            'inst_5d': 450000,
            'score': 78.0,
            'contraction_ratio': 0.51,
            'entry_price': 185000,
            'status': 'OPEN',
            'exit_price': None,
            'exit_date': None,
            'return_pct': None,
            'hold_days': 0
        },
        {
            'signal_date': today,
            'ticker': '123410',
            'foreign_5d': 1036584,
            'inst_5d': 223456,
            'score': 75.5,
            'contraction_ratio': 0.41,
            'entry_price': 8240,
            'status': 'OPEN',
            'exit_price': None,
            'exit_date': None,
            'return_pct': None,
            'hold_days': 0
        },
        {
            'signal_date': yesterday,
            'ticker': '035420',
            'foreign_5d': 680000,
            'inst_5d': 320000,
            'score': 70.0,
            'contraction_ratio': 0.58,
            'entry_price': 210000,
            'status': 'OPEN',
            'exit_price': None,
            'exit_date': None,
            'return_pct': None,
            'hold_days': 1
        },
        {
            'signal_date': yesterday,
            'ticker': '086520',
            'foreign_5d': 2100000,
            'inst_5d': 890000,
            'score': 88.0,
            'contraction_ratio': 0.38,
            'entry_price': 95000,
            'status': 'OPEN',
            'exit_price': None,
            'exit_date': None,
            'return_pct': None,
            'hold_days': 1
        },
    ]
    return pd.DataFrame(signals)


def create_demo_institutional_data():
    """데모 수급 데이터"""
    stocks = [
        ('005930', 1500000, 800000, 78.5),
        ('000660', 920000, 450000, 72.0),
        ('123410', 1036584, 223456, 75.5),
        ('035420', 680000, 320000, 65.0),
        ('086520', 2100000, 890000, 88.0),
        ('196170', 430000, 180000, 61.0),
        ('051910', -250000, 150000, 45.0),
        ('006400', 310000, 420000, 63.0),
    ]

    today = datetime.now().strftime('%Y-%m-%d')
    records = []

    for ticker, foreign_5d, inst_5d, sdi in stocks:
        records.append({
            'ticker': ticker,
            'scrape_date': today,
            'data_source': 'demo',
            'total_days': 30,
            'institutional_net_buy_60d': inst_5d * 8,
            'institutional_net_buy_20d': inst_5d * 3,
            'institutional_net_buy_10d': inst_5d * 2,
            'institutional_net_buy_5d': inst_5d,
            'foreign_net_buy_60d': foreign_5d * 8,
            'foreign_net_buy_20d': foreign_5d * 3,
            'foreign_net_buy_10d': foreign_5d * 2,
            'foreign_net_buy_5d': foreign_5d,
            'institutional_ratio_20d': 5.2,
            'foreign_ratio_20d': 8.1,
            'total_volume_20d': 15000000,
            'institutional_trend': 'accumulation' if inst_5d > 0 else 'distribution',
            'foreign_trend': 'accumulation' if foreign_5d > 0 else 'distribution',
            'supply_demand_index': sdi,
            'supply_demand_stage': '매집' if sdi >= 70 else ('약매집' if sdi >= 60 else '중립'),
            'strong_accumulation': 1 if sdi >= 85 else 0,
            'accumulation_signal': 1 if sdi >= 60 else 0,
            'accumulation_intensity': '강함' if sdi >= 85 else '보통',
        })

    return pd.DataFrame(records)


def create_demo_prices():
    """데모 가격 데이터"""
    base_prices = {
        '005930': 72000,
        '000660': 185000,
        '123410': 8240,
        '035420': 210000,
        '086520': 95000,
        '196170': 105000,
        '051910': 340000,
        '006400': 420000,
    }

    all_dfs = []
    for ticker, base_price in base_prices.items():
        df = generate_price_series(base_price, days=60)
        df['ticker'] = ticker
        all_dfs.append(df)

    return pd.concat(all_dfs, ignore_index=True)


def main():
    """데모 데이터 생성"""
    print("🎯 데모 데이터 생성 중...")

    # 주식 목록
    stocks_df = create_demo_stock_list()
    stocks_path = os.path.join(DATA_DIR, 'korean_stocks_list.csv')
    stocks_df.to_csv(stocks_path, index=False, encoding='utf-8-sig')
    print(f"✅ 주식 목록: {stocks_path} ({len(stocks_df)}개)")

    # 시그널
    signals_df = create_demo_signals()
    signals_path = os.path.join(DATA_DIR, 'signals_log.csv')
    signals_df.to_csv(signals_path, index=False, encoding='utf-8-sig')
    print(f"✅ 시그널 로그: {signals_path} ({len(signals_df)}개)")

    # 수급 데이터
    inst_df = create_demo_institutional_data()
    inst_path = os.path.join(DATA_DIR, 'all_institutional_trend_data.csv')
    inst_df.to_csv(inst_path, index=False, encoding='utf-8-sig')
    print(f"✅ 수급 데이터: {inst_path} ({len(inst_df)}개)")

    # 가격 데이터
    prices_df = create_demo_prices()
    prices_path = os.path.join(DATA_DIR, 'daily_prices.csv')
    prices_df.to_csv(prices_path, index=False, encoding='utf-8-sig')
    print(f"✅ 가격 데이터: {prices_path} ({len(prices_df)}개 레코드)")

    # AI 분석 결과 더미
    today = datetime.now().strftime('%Y-%m-%d')
    ai_data = {
        'market_indices': {
            'kospi': {'value': 2650.0, 'change_pct': 0.85},
            'kosdaq': {'value': 860.0, 'change_pct': 1.2}
        },
        'signals': [
            {
                'ticker': '005930',
                'name': '삼성전자',
                'score': 82.5,
                'contraction_ratio': 0.45,
                'foreign_5d': 1500000,
                'inst_5d': 800000,
                'entry_price': 72000,
                'current_price': 73500,
                'return_pct': 2.08,
                'fundamentals': {'per': '14.2', 'pbr': '1.8', 'roe': '12.68%', 'marcap': '440조원', 'div_yield': '2.1%', 'eps': '5,071원', 'bps': '40,000원'},
                'news': [
                    {'title': '삼성전자, HBM3E 양산 본격화', 'summary': '엔비디아향 HBM3E 메모리 공급 계약 체결로 AI 반도체 수혜 전망', 'url': 'https://example.com/1'},
                    {'title': '3Q 영업이익 컨센서스 상회', 'summary': '반도체 부문 실적 회복으로 3분기 영업이익 9.1조원 예상', 'url': 'https://example.com/2'}
                ],
                'gpt_recommendation': {'action': 'BUY', 'confidence': 78, 'reason': 'HBM3E 공급 확대와 반도체 사이클 회복으로 매수 유효'},
                'gemini_recommendation': {'action': 'BUY', 'confidence': 82, 'reason': '외인 지속 매수와 AI 반도체 수혜 기대'}
            }
        ],
        'generated_at': datetime.now().isoformat(),
        'signal_date': today
    }

    ai_dir = os.path.join(DATA_DIR, 'data')
    os.makedirs(ai_dir, exist_ok=True)
    ai_path = os.path.join(ai_dir, 'kr_ai_analysis.json')
    with open(ai_path, 'w', encoding='utf-8') as f:
        json.dump(ai_data, f, ensure_ascii=False, indent=2)
    print(f"✅ AI 분석 더미: {ai_path}")

    print("\n🎉 데모 데이터 생성 완료!")
    print("   서버 실행: python flask_app.py")
    print("   대시보드:  http://127.0.0.1:5001/app")


if __name__ == '__main__':
    main()
