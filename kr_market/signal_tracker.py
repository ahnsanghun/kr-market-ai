#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
KR Market - Signal Tracker
실시간 시그널 기록 및 성과 추적 시스템
"""
import pandas as pd
import numpy as np
import os
import json
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
import logging

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


class SignalTracker:
    """시그널 추적 및 성과 기록"""

    def __init__(self, data_dir: str = None):
        self.data_dir = data_dir or os.path.dirname(os.path.abspath(__file__))
        self.signals_log_path = os.path.join(self.data_dir, 'signals_log.csv')
        self.performance_path = os.path.join(self.data_dir, 'strategy_performance.json')

        # 전략 파라미터
        self.strategy_params = {
            'foreign_min': 50000,
            'consecutive_min': 3,
            'contraction_max': 0.8,
            'near_high_pct': 0.92,
            'hold_days': 5,
            'stop_loss_pct': 7.0,
        }

        # 로컬 가격 데이터 로드
        self.price_df = self._load_price_data()

        logger.info("✅ Signal Tracker 초기화 완료")

    def _load_price_data(self) -> pd.DataFrame:
        """로컬 가격 데이터 로드"""
        price_path = os.path.join(self.data_dir, 'daily_prices.csv')

        if os.path.exists(price_path):
            df = pd.read_csv(price_path, low_memory=False)
            df['ticker'] = df['ticker'].astype(str).str.zfill(6)
            df['date'] = pd.to_datetime(df['date'])
            logger.info(f"   📊 가격 데이터 로드: {len(df):,}개 레코드")
            return df
        else:
            logger.warning("⚠️ 가격 데이터 파일이 없습니다")
            return pd.DataFrame()

    def detect_vcp_forming(self, ticker: str) -> Tuple[bool, Dict]:
        """VCP 형성 초기 감지 (로컬 데이터 사용)"""
        try:
            if self.price_df.empty:
                return False, {}

            ticker_prices = self.price_df[self.price_df['ticker'] == ticker].sort_values('date')

            if len(ticker_prices) < 20:
                return False, {}

            recent = ticker_prices.tail(20)

            price_col = 'current_price' if 'current_price' in recent.columns else 'close'
            high_col = 'high' if 'high' in recent.columns else price_col
            low_col = 'low' if 'low' in recent.columns else price_col

            first_half = recent.head(10)
            second_half = recent.tail(10)

            range_first = first_half[high_col].max() - first_half[low_col].min()
            range_second = second_half[high_col].max() - second_half[low_col].min()

            if range_first == 0:
                return False, {}

            contraction = range_second / range_first
            current_price = recent.iloc[-1][price_col]
            recent_high = recent[price_col].max()

            near_high = current_price >= recent_high * self.strategy_params['near_high_pct']
            contracting = contraction <= self.strategy_params['contraction_max']

            is_vcp = near_high and contracting

            return is_vcp, {
                'contraction_ratio': round(contraction, 3),
                'price_from_high_pct': round((recent_high - current_price) / recent_high * 100, 2),
                'current_price': round(float(current_price), 0),
                'recent_high': round(float(recent_high), 0)
            }

        except Exception as e:
            logger.warning(f"⚠️ {ticker} VCP 감지 실패: {e}")
            return False, {}

    def scan_today_signals(self) -> pd.DataFrame:
        """오늘의 시그널 스캔"""
        logger.info("🔍 오늘의 시그널 스캔 시작...")

        inst_path = os.path.join(self.data_dir, 'all_institutional_trend_data.csv')

        if not os.path.exists(inst_path):
            logger.error("❌ 수급 데이터 파일이 없습니다")
            return pd.DataFrame()

        df = pd.read_csv(inst_path, encoding='utf-8-sig')
        df['ticker'] = df['ticker'].astype(str).str.zfill(6)

        # 기본 필터: 외인 매수 + 수급지수
        signals = df[
            (df['foreign_net_buy_5d'] >= self.strategy_params['foreign_min']) &
            (df['supply_demand_index'] >= 60)
        ].copy()

        logger.info(f"   기본 필터 통과: {len(signals)}개 종목")

        # VCP 필터 적용
        vcp_signals = []
        for _, row in signals.iterrows():
            ticker = row['ticker']
            is_vcp, vcp_info = self.detect_vcp_forming(ticker)

            if is_vcp:
                signal = {
                    'signal_date': datetime.now().strftime('%Y-%m-%d'),
                    'ticker': ticker,
                    'foreign_5d': row['foreign_net_buy_5d'],
                    'inst_5d': row['institutional_net_buy_5d'] if 'institutional_net_buy_5d' in row else 0,
                    'score': row['supply_demand_index'],
                    'contraction_ratio': vcp_info.get('contraction_ratio'),
                    'entry_price': vcp_info.get('current_price'),
                    'status': 'OPEN',
                    'exit_price': None,
                    'exit_date': None,
                    'return_pct': None,
                    'hold_days': 0
                }
                vcp_signals.append(signal)

        signals_df = pd.DataFrame(vcp_signals)

        if not signals_df.empty:
            self._append_to_log(signals_df)

        logger.info(f"✅ 오늘 VCP 시그널: {len(signals_df)}개")
        return signals_df

    def _append_to_log(self, new_signals: pd.DataFrame):
        """시그널을 로그 파일에 추가"""
        if os.path.exists(self.signals_log_path):
            existing = pd.read_csv(self.signals_log_path, encoding='utf-8-sig')
            existing['ticker'] = existing['ticker'].astype(str).str.zfill(6)

            # 오늘 날짜의 기존 시그널 제거 (중복 방지)
            today = datetime.now().strftime('%Y-%m-%d')
            existing = existing[existing['signal_date'] != today]

            combined = pd.concat([existing, new_signals], ignore_index=True)
        else:
            combined = new_signals

        combined.to_csv(self.signals_log_path, index=False, encoding='utf-8-sig')
        logger.info(f"✅ 시그널 로그 저장: {self.signals_log_path}")

    def update_open_signals(self):
        """열린 시그널 성과 업데이트"""
        if not os.path.exists(self.signals_log_path):
            return

        df = pd.read_csv(self.signals_log_path, encoding='utf-8-sig')
        df['ticker'] = df['ticker'].astype(str).str.zfill(6)

        open_signals = df[df['status'] == 'OPEN']

        if self.price_df.empty:
            logger.warning("가격 데이터 없음, 업데이트 건너뜀")
            return

        price_col = 'current_price' if 'current_price' in self.price_df.columns else 'close'

        for idx, row in open_signals.iterrows():
            ticker = row['ticker']
            entry_price = row['entry_price']
            signal_date = pd.to_datetime(row['signal_date'])
            hold_days = (datetime.now() - signal_date).days

            ticker_prices = self.price_df[self.price_df['ticker'] == ticker].sort_values('date')

            if len(ticker_prices) > 0:
                current_price = ticker_prices.iloc[-1][price_col]
                return_pct = (current_price - entry_price) / entry_price * 100

                should_close = False

                if return_pct <= -self.strategy_params['stop_loss_pct']:
                    should_close = True
                    close_reason = "STOP_LOSS"
                elif hold_days >= self.strategy_params['hold_days']:
                    should_close = True
                    close_reason = "TIME_EXIT"

                if should_close:
                    df.at[idx, 'status'] = 'CLOSED'
                    df.at[idx, 'exit_price'] = round(float(current_price), 0)
                    df.at[idx, 'exit_date'] = datetime.now().strftime('%Y-%m-%d')
                    df.at[idx, 'return_pct'] = round(return_pct, 2)
                    df.at[idx, 'hold_days'] = hold_days

        df.to_csv(self.signals_log_path, index=False, encoding='utf-8-sig')

    def get_performance_report(self) -> Dict:
        """전략 성과 리포트"""
        if not os.path.exists(self.signals_log_path):
            return {"error": "시그널 로그가 없습니다"}

        df = pd.read_csv(self.signals_log_path, encoding='utf-8-sig')

        closed = df[df['status'] == 'CLOSED']
        open_signals = df[df['status'] == 'OPEN']

        if len(closed) == 0:
            return {
                "message": "아직 청산된 시그널이 없습니다",
                "open_signals": len(open_signals)
            }

        wins = len(closed[closed['return_pct'] > 0])
        losses = len(closed[closed['return_pct'] <= 0])

        return {
            "period": f"{closed['signal_date'].min()} ~ {closed['exit_date'].max()}",
            "total_signals": len(df),
            "closed_signals": len(closed),
            "open_signals": len(open_signals),
            "wins": wins,
            "losses": losses,
            "win_rate": round(wins / len(closed) * 100, 1),
            "avg_return": round(closed['return_pct'].mean(), 2),
            "total_return": round(closed['return_pct'].sum(), 2),
            "best_trade": round(closed['return_pct'].max(), 2),
            "worst_trade": round(closed['return_pct'].min(), 2),
            "avg_hold_days": round(closed['hold_days'].mean(), 1),
            "strategy_params": self.strategy_params
        }


if __name__ == '__main__':
    tracker = SignalTracker()
    tracker.update_open_signals()
    signals = tracker.scan_today_signals()
    print(f"시그널: {len(signals)}개")
    report = tracker.get_performance_report()
    print(json.dumps(report, ensure_ascii=False, indent=2))
