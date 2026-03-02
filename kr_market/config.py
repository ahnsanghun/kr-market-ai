"""
KR Market Configuration
"""
from dataclasses import dataclass, field
from typing import Dict


@dataclass
class VCPConfig:
    """VCP Pattern Detection Configuration"""
    min_score: int = 60
    max_contraction_ratio: float = 0.8
    near_high_pct: float = 0.92
    foreign_min: int = 50_000
    consecutive_min: int = 3
    hold_days: int = 5
    stop_loss_pct: float = 7.0


@dataclass
class ScoringWeights:
    """Scoring weight configuration"""
    weight_foreign: float = 0.40
    weight_inst: float = 0.30
    weight_technical: float = 0.20
    weight_fundamental: float = 0.10


@dataclass
class BacktestConfig:
    """Backtest parameters"""
    stop_loss_pct: float = 5.0
    take_profit_pct: float = 15.0
    trailing_stop_pct: float = 5.0
    max_hold_days: int = 15
    position_size_pct: float = 10.0
    max_positions: int = 10


@dataclass
class TrendConfig:
    """Trend analysis thresholds"""
    strong_buy_inst: int = 3_000_000
    buy_inst: int = 1_000_000
    strong_buy_foreign: int = 5_000_000
    buy_foreign: int = 2_000_000
    high_ratio_inst: float = 8.0
    high_ratio_foreign: float = 12.0


# Default instances
DEFAULT_VCP_CONFIG = VCPConfig()
DEFAULT_SCORING = ScoringWeights()
DEFAULT_BACKTEST = BacktestConfig()
DEFAULT_TREND = TrendConfig()
