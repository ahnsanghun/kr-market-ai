#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Daily Price Data Creator
pykrx를 활용한 한국 주식 2년치 일봉 데이터 생성
"""
import os
import sys
import pandas as pd
from datetime import datetime, timedelta
from tqdm import tqdm

# 상위 디렉토리 추가
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


def get_kr_stock_list():
    """한국 주식 목록 로드"""
    data_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    stocks_file = os.path.join(data_dir, 'korean_stocks_list.csv')

    if os.path.exists(stocks_file):
        df = pd.read_csv(stocks_file, encoding='utf-8-sig', dtype={'ticker': str})
        df['ticker'] = df['ticker'].astype(str).str.zfill(6)
        return df
    else:
        print("⚠️ korean_stocks_list.csv 없음. pykrx로 목록 생성...")
        return create_kr_stock_list()


def create_kr_stock_list():
    """pykrx로 주식 목록 생성"""
    try:
        from pykrx import stock
        today = datetime.now().strftime("%Y%m%d")

        kospi_tickers = stock.get_market_ticker_list(today, market='KOSPI')
        kosdaq_tickers = stock.get_market_ticker_list(today, market='KOSDAQ')

        records = []
        for ticker in kospi_tickers:
            name = stock.get_market_ticker_name(ticker)
            records.append({'ticker': ticker.zfill(6), 'name': name, 'market': 'KOSPI'})

        for ticker in kosdaq_tickers:
            name = stock.get_market_ticker_name(ticker)
            records.append({'ticker': ticker.zfill(6), 'name': name, 'market': 'KOSDAQ'})

        df = pd.DataFrame(records)

        data_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        save_path = os.path.join(data_dir, 'korean_stocks_list.csv')
        df.to_csv(save_path, index=False, encoding='utf-8-sig')
        print(f"✅ 주식 목록 저장: {len(df)}개 종목")

        return df

    except Exception as e:
        print(f"❌ 주식 목록 생성 실패: {e}")
        return pd.DataFrame()


def download_daily_prices(stocks_df: pd.DataFrame, days: int = 730):
    """일별 가격 데이터 다운로드"""
    from pykrx import stock

    end_date = datetime.now().strftime("%Y%m%d")
    start_date = (datetime.now() - timedelta(days=days)).strftime("%Y%m%d")

    print(f"📊 가격 데이터 다운로드: {start_date} ~ {end_date}")
    print(f"   대상 종목: {len(stocks_df)}개")

    all_records = []
    errors = 0

    for _, row in tqdm(stocks_df.iterrows(), total=len(stocks_df), desc="다운로드"):
        ticker = row['ticker']

        try:
            df = stock.get_market_ohlcv(start_date, end_date, ticker)

            if df.empty:
                continue

            df = df.reset_index()
            df.columns = [c if c != '날짜' else 'date' for c in df.columns]
            df = df.rename(columns={
                '시가': 'open',
                '고가': 'high',
                '저가': 'low',
                '종가': 'close',
                '거래량': 'volume'
            })

            df['ticker'] = ticker
            df['date'] = pd.to_datetime(df['date'])

            keep_cols = ['date', 'ticker', 'open', 'high', 'low', 'close', 'volume']
            available = [c for c in keep_cols if c in df.columns]
            df = df[available]

            all_records.append(df)

        except Exception as e:
            errors += 1
            if errors <= 5:
                print(f"⚠️ {ticker} 오류: {e}")

    if not all_records:
        print("❌ 다운로드된 데이터 없음")
        return pd.DataFrame()

    result = pd.concat(all_records, ignore_index=True)
    print(f"✅ 총 {len(result):,}개 레코드 다운로드 (오류: {errors}개)")

    return result


def main():
    """메인 실행"""
    print("🚀 Daily Price Data Creator 시작")

    data_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    save_path = os.path.join(data_dir, 'daily_prices.csv')

    # 주식 목록 로드
    stocks_df = get_kr_stock_list()

    if stocks_df.empty:
        print("❌ 주식 목록 없음, 종료")
        return

    # 가격 데이터 다운로드
    prices_df = download_daily_prices(stocks_df)

    if prices_df.empty:
        print("❌ 가격 데이터 없음, 종료")
        return

    # 저장
    prices_df.to_csv(save_path, index=False, encoding='utf-8-sig')
    print(f"✅ 저장 완료: {save_path} ({len(prices_df):,}개 레코드)")


if __name__ == '__main__':
    main()
