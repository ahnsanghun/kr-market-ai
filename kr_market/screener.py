"""
KR Market Screener
VCP 패턴 스크리닝 및 스마트머니 추적
"""
import pandas as pd
import numpy as np
import os
import logging
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class SmartMoneySignal:
    ticker: str
    name: str
    score: float
    foreign_5d: int
    inst_5d: int
    contraction_ratio: float
    entry_price: float
    market: str = ''


class SmartMoneyScreener:
    """Smart Money Screener - 외인/기관 매집 종목 탐지"""

    def __init__(self, data_dir: str = None):
        self.data_dir = data_dir or os.path.dirname(os.path.abspath(__file__))

        # 가중치
        self.weight_foreign = 0.40
        self.weight_inst = 0.30
        self.weight_technical = 0.20
        self.weight_fundamental = 0.10

    def detect_vcp_pattern(
        self,
        prices_df: pd.DataFrame,
        lookback: int = 20,
        contraction_threshold: float = 0.7
    ) -> Tuple[bool, Dict]:
        """VCP (Volatility Contraction Pattern) 감지"""
        if len(prices_df) < lookback:
            return False, {}

        recent = prices_df.tail(lookback).copy()

        price_col = 'current_price' if 'current_price' in recent.columns else 'close'
        high_col = 'high' if 'high' in recent.columns else price_col
        low_col = 'low' if 'low' in recent.columns else price_col

        first_half = recent.head(lookback // 2)
        second_half = recent.tail(lookback // 2)

        range_first = first_half[high_col].max() - first_half[low_col].min()
        range_second = second_half[high_col].max() - second_half[low_col].min()

        if range_first == 0:
            return False, {}

        contraction_ratio = range_second / range_first

        current_price = recent.iloc[-1][price_col]
        recent_high = recent[price_col].max()
        price_near_high = current_price >= recent_high * 0.95

        price_start = recent.iloc[0][price_col]
        is_uptrend = current_price > price_start * 0.98

        is_vcp = (
            contraction_ratio <= contraction_threshold
            and price_near_high
            and is_uptrend
        )

        return is_vcp, {
            'contraction_ratio': round(float(contraction_ratio), 3),
            'price_from_high_pct': round((float(recent_high) - float(current_price)) / float(recent_high) * 100, 2),
            'price_near_high': bool(price_near_high),
            'is_uptrend': bool(is_uptrend),
            'current_price': round(float(current_price), 0)
        }

    def calculate_vcp_score(self, vcp_info: Dict) -> float:
        """VCP 신호 강도 점수 (0-20점)"""
        if not vcp_info:
            return 0.0

        score = 0.0

        contraction = vcp_info.get('contraction_ratio', 1.0)
        if contraction <= 0.3:
            score += 10.0
        elif contraction <= 0.5:
            score += 7.0
        elif contraction <= 0.7:
            score += 4.0

        if vcp_info.get('price_near_high', False):
            score += 5.0

        if vcp_info.get('is_uptrend', False):
            score += 5.0

        return score

    def screen_stocks(self, price_df: pd.DataFrame, inst_df: pd.DataFrame) -> List[SmartMoneySignal]:
        """전체 스크리닝 실행"""
        signals = []

        if inst_df.empty or price_df.empty:
            return signals

        # 기본 수급 필터
        filtered = inst_df[
            (inst_df.get('foreign_net_buy_5d', pd.Series(dtype=int)) > 0) |
            (inst_df.get('supply_demand_index', pd.Series(dtype=float)) >= 60)
        ].copy()

        for _, row in filtered.iterrows():
            ticker = str(row['ticker']).zfill(6)

            ticker_prices = price_df[price_df['ticker'] == ticker].sort_values('date')

            if len(ticker_prices) < 20:
                continue

            is_vcp, vcp_info = self.detect_vcp_pattern(ticker_prices)

            if not is_vcp:
                continue

            vcp_score = self.calculate_vcp_score(vcp_info)
            supply_score = float(row.get('supply_demand_index', 50))
            total_score = (vcp_score / 20 * 100 * self.weight_technical) + (supply_score * (self.weight_foreign + self.weight_inst))

            signals.append(SmartMoneySignal(
                ticker=ticker,
                name=str(row.get('name', '')),
                score=round(total_score, 1),
                foreign_5d=int(row.get('foreign_net_buy_5d', 0)),
                inst_5d=int(row.get('institutional_net_buy_5d', 0)),
                contraction_ratio=vcp_info.get('contraction_ratio', 1.0),
                entry_price=vcp_info.get('current_price', 0),
                market=str(row.get('market', ''))
            ))

        return sorted(signals, key=lambda x: x.score, reverse=True)
