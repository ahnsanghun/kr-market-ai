#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Enhanced Korean Institutional Trend Analyzer
네이버 금융에서 외인/기관 순매매 데이터 수집
"""
import os
import sys
import json
import time
import logging
import requests
import pandas as pd
import numpy as np
from pathlib import Path
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict, field
from typing import Optional, List, Dict
from concurrent.futures import ThreadPoolExecutor, as_completed
from bs4 import BeautifulSoup

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


@dataclass
class TrendConfig:
    """트렌드 분석 임계값"""
    strong_buy_inst: int = 3_000_000
    buy_inst: int = 1_000_000
    strong_buy_foreign: int = 5_000_000
    buy_foreign: int = 2_000_000
    high_ratio_inst: float = 8.0
    high_ratio_foreign: float = 12.0


@dataclass
class InstitutionalData:
    """기관/외인 데이터"""
    ticker: str
    scrape_date: str
    data_source: str
    total_days: int

    institutional_net_buy_60d: int = 0
    institutional_net_buy_20d: int = 0
    institutional_net_buy_10d: int = 0
    institutional_net_buy_5d: int = 0

    foreign_net_buy_60d: int = 0
    foreign_net_buy_20d: int = 0
    foreign_net_buy_10d: int = 0
    foreign_net_buy_5d: int = 0

    institutional_ratio_20d: float = 0.0
    foreign_ratio_20d: float = 0.0
    total_volume_20d: int = 0

    institutional_trend: str = 'neutral'
    foreign_trend: str = 'neutral'
    supply_demand_index: float = 50.0
    supply_demand_stage: str = '중립'

    strong_accumulation: int = 0
    accumulation_signal: int = 0
    accumulation_intensity: str = '보통'


class EnhancedKoreanInstitutionalTrendAnalyzer:
    """한국 기관/외인 트렌드 분석기"""

    SUPPLY_DEMAND_STAGES = {
        (85, 100): '강한매집',
        (70, 84): '매집',
        (60, 69): '약매집',
        (40, 59): '중립',
        (30, 39): '약분산',
        (15, 29): '분산',
        (0, 14): '강한분산',
    }

    def __init__(self, data_dir: str = None):
        self.data_dir = Path(data_dir or os.path.dirname(os.path.abspath(__file__)))
        self.output_path = self.data_dir / 'all_institutional_trend_data.csv'
        self.config = TrendConfig()

        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36'
        })
        self.request_delay = 0.5
        self.max_retries = 3

    def _get_supply_demand_stage(self, score: float) -> str:
        """수급 단계 반환"""
        for (low, high), stage in self.SUPPLY_DEMAND_STAGES.items():
            if low <= score <= high:
                return stage
        return '중립'

    def scrape_naver_institutional_data(self, ticker: str) -> Optional[InstitutionalData]:
        """네이버 금융에서 외인/기관 데이터 스크래핑"""
        url = f"https://finance.naver.com/item/frgn.naver?code={ticker}"

        for attempt in range(self.max_retries):
            try:
                resp = self.session.get(url, timeout=10)
                resp.encoding = 'euc-kr'

                if resp.status_code != 200:
                    time.sleep(self.request_delay * (attempt + 1))
                    continue

                soup = BeautifulSoup(resp.text, 'html.parser')
                daily_data = self._parse_daily_data(soup)

                if len(daily_data) < 5:
                    return None

                return self._compute_metrics(ticker, daily_data)

            except Exception as e:
                if attempt < self.max_retries - 1:
                    time.sleep(self.request_delay * (attempt + 1))
                else:
                    logger.debug(f"스크래핑 실패 {ticker}: {e}")

        return None

    def _parse_daily_data(self, soup: BeautifulSoup) -> List[Dict]:
        """HTML에서 일별 데이터 파싱"""
        daily_data = []

        table = soup.find('table', class_='type2')
        if not table:
            return daily_data

        rows = table.find_all('tr')
        for row in rows:
            cols = row.find_all('td')
            if len(cols) < 6:
                continue

            try:
                date_str = cols[0].get_text(strip=True)
                if not date_str or not date_str[0].isdigit():
                    continue

                def parse_num(text):
                    text = text.replace(',', '').replace('+', '').strip()
                    if text in ('', '-', '--'):
                        return 0
                    try:
                        return int(text)
                    except:
                        return 0

                close_price = parse_num(cols[1].get_text(strip=True))
                volume = parse_num(cols[2].get_text(strip=True))
                inst_net = parse_num(cols[4].get_text(strip=True))
                foreign_net = parse_num(cols[5].get_text(strip=True))

                if close_price > 0:
                    daily_data.append({
                        'date': date_str,
                        'close': close_price,
                        'volume': volume,
                        'inst_net': inst_net,
                        'foreign_net': foreign_net
                    })

            except Exception:
                continue

        return daily_data[:60]  # 최대 60일

    def _compute_metrics(self, ticker: str, daily_data: List[Dict]) -> InstitutionalData:
        """수급 지표 계산"""
        df = pd.DataFrame(daily_data)

        today = datetime.now().strftime('%Y-%m-%d')

        # 기간별 순매수 합계
        inst_60d = int(df['inst_net'].sum())
        inst_20d = int(df.head(20)['inst_net'].sum())
        inst_10d = int(df.head(10)['inst_net'].sum())
        inst_5d = int(df.head(5)['inst_net'].sum())

        foreign_60d = int(df['foreign_net'].sum())
        foreign_20d = int(df.head(20)['foreign_net'].sum())
        foreign_10d = int(df.head(10)['foreign_net'].sum())
        foreign_5d = int(df.head(5)['foreign_net'].sum())

        total_vol_20d = int(df.head(20)['volume'].sum())

        # 비율 계산
        inst_ratio_20d = (abs(inst_20d) / total_vol_20d * 100) if total_vol_20d > 0 else 0
        foreign_ratio_20d = (abs(foreign_20d) / total_vol_20d * 100) if total_vol_20d > 0 else 0

        # 트렌드 결정
        inst_trend = 'accumulation' if inst_5d > 0 else ('distribution' if inst_5d < 0 else 'neutral')
        foreign_trend = 'accumulation' if foreign_5d > 0 else ('distribution' if foreign_5d < 0 else 'neutral')

        # 수급지수 계산 (0-100)
        inst_score = self._calculate_investor_score(inst_60d, inst_20d, inst_5d, inst_ratio_20d, 'inst')
        foreign_score = self._calculate_investor_score(foreign_60d, foreign_20d, foreign_5d, foreign_ratio_20d, 'foreign')

        vol_weight = min(total_vol_20d / 10_000_000, 1.0)
        supply_demand_index = min(max((inst_score + foreign_score) * (0.8 + 0.2 * vol_weight), 0), 100)

        stage = self._get_supply_demand_stage(supply_demand_index)

        # 매집 신호
        strong_acc = 1 if (
            inst_5d >= self.config.strong_buy_inst or foreign_5d >= self.config.strong_buy_foreign
        ) else 0
        acc_signal = 1 if supply_demand_index >= 60 else 0
        acc_intensity = '강함' if strong_acc else ('보통' if acc_signal else '약함')

        return InstitutionalData(
            ticker=ticker,
            scrape_date=today,
            data_source='naver_finance',
            total_days=len(df),
            institutional_net_buy_60d=inst_60d,
            institutional_net_buy_20d=inst_20d,
            institutional_net_buy_10d=inst_10d,
            institutional_net_buy_5d=inst_5d,
            foreign_net_buy_60d=foreign_60d,
            foreign_net_buy_20d=foreign_20d,
            foreign_net_buy_10d=foreign_10d,
            foreign_net_buy_5d=foreign_5d,
            institutional_ratio_20d=round(inst_ratio_20d, 2),
            foreign_ratio_20d=round(foreign_ratio_20d, 2),
            total_volume_20d=total_vol_20d,
            institutional_trend=inst_trend,
            foreign_trend=foreign_trend,
            supply_demand_index=round(supply_demand_index, 1),
            supply_demand_stage=stage,
            strong_accumulation=strong_acc,
            accumulation_signal=acc_signal,
            accumulation_intensity=acc_intensity
        )

    def _calculate_investor_score(self, net_60d: int, net_20d: int, net_5d: int, ratio: float, inv_type: str) -> float:
        """투자자별 점수 계산 (0-50)"""
        score = 0.0

        strong_thresh = self.config.strong_buy_inst if inv_type == 'inst' else self.config.strong_buy_foreign
        buy_thresh = self.config.buy_inst if inv_type == 'inst' else self.config.buy_foreign

        # 5일 순매수 (25점)
        if net_5d >= strong_thresh:
            score += 25
        elif net_5d >= buy_thresh:
            score += 15
        elif net_5d > 0:
            score += 8
        elif net_5d < 0:
            score -= 5

        # 20일 순매수 (15점)
        if net_20d > 0:
            score += min(net_20d / strong_thresh * 15, 15)

        # 비율 (10점)
        high_ratio = self.config.high_ratio_inst if inv_type == 'inst' else self.config.high_ratio_foreign
        if ratio >= high_ratio:
            score += 10
        elif ratio > 0:
            score += ratio / high_ratio * 10

        return min(max(score, 0), 50)

    def load_stock_list(self) -> pd.DataFrame:
        """주식 목록 로드"""
        stocks_path = self.data_dir / 'korean_stocks_list.csv'

        if stocks_path.exists():
            df = pd.read_csv(stocks_path, encoding='utf-8-sig', dtype={'ticker': str})
            df['ticker'] = df['ticker'].astype(str).str.zfill(6)
            return df
        else:
            logger.warning("korean_stocks_list.csv 없음. pykrx로 생성...")
            return self._create_stock_list()

    def _create_stock_list(self) -> pd.DataFrame:
        """pykrx로 주식 목록 생성"""
        try:
            from pykrx import stock
            today = datetime.now().strftime("%Y%m%d")

            records = []
            for market in ['KOSPI', 'KOSDAQ']:
                tickers = stock.get_market_ticker_list(today, market=market)
                for t in tickers:
                    name = stock.get_market_ticker_name(t)
                    records.append({'ticker': t.zfill(6), 'name': name, 'market': market})

            df = pd.DataFrame(records)
            save_path = self.data_dir / 'korean_stocks_list.csv'
            df.to_csv(save_path, index=False, encoding='utf-8-sig')
            logger.info(f"✅ 주식 목록 생성: {len(df)}개")
            return df

        except Exception as e:
            logger.error(f"주식 목록 생성 실패: {e}")
            return pd.DataFrame()

    def download_all(self, max_stocks: int = None, max_workers: int = 5):
        """전체 종목 수급 데이터 수집 (멀티스레드)"""
        stocks_df = self.load_stock_list()

        if stocks_df.empty:
            logger.error("주식 목록 없음")
            return

        tickers = stocks_df['ticker'].tolist()
        if max_stocks:
            tickers = tickers[:max_stocks]

        logger.info(f"🔍 수급 데이터 수집 시작: {len(tickers)}개 종목")

        results = []
        errors = 0

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = {executor.submit(self.scrape_naver_institutional_data, t): t for t in tickers}

            for i, future in enumerate(as_completed(futures)):
                ticker = futures[future]
                try:
                    data = future.result()
                    if data:
                        results.append(asdict(data))
                except Exception as e:
                    errors += 1

                if (i + 1) % 100 == 0:
                    logger.info(f"   진행: {i+1}/{len(tickers)} (수집: {len(results)}, 오류: {errors})")

                time.sleep(self.request_delay / max_workers)

        if not results:
            logger.error("수집된 데이터 없음")
            return

        df = pd.DataFrame(results)
        df.to_csv(self.output_path, index=False, encoding='utf-8-sig')
        logger.info(f"✅ 수급 데이터 저장: {self.output_path} ({len(df)}개 종목)")


def main():
    """메인 실행"""
    data_dir = os.path.dirname(os.path.abspath(__file__))
    analyzer = EnhancedKoreanInstitutionalTrendAnalyzer(data_dir=data_dir)

    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--max-stocks', type=int, default=None)
    parser.add_argument('--workers', type=int, default=5)
    args = parser.parse_args()

    analyzer.download_all(max_stocks=args.max_stocks, max_workers=args.workers)


if __name__ == '__main__':
    main()
