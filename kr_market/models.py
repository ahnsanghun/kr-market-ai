"""
KR Market Data Models
"""
from dataclasses import dataclass, field
from typing import Dict, List, Optional


@dataclass
class InstitutionalData:
    """Complete institutional data structure"""
    ticker: str
    scrape_date: str
    data_source: str
    total_days: int

    # Net buy amounts by period
    institutional_net_buy_60d: int = 0
    institutional_net_buy_20d: int = 0
    institutional_net_buy_10d: int = 0
    institutional_net_buy_5d: int = 0

    foreign_net_buy_60d: int = 0
    foreign_net_buy_20d: int = 0
    foreign_net_buy_10d: int = 0
    foreign_net_buy_5d: int = 0

    # Volume ratios
    institutional_ratio_20d: float = 0.0
    foreign_ratio_20d: float = 0.0
    total_volume_20d: int = 0

    # Trend analysis
    institutional_trend: str = 'neutral'
    foreign_trend: str = 'neutral'
    supply_demand_index: float = 50.0
    supply_demand_stage: str = '중립'

    # Accumulation signals
    strong_accumulation: int = 0
    accumulation_signal: int = 0
    accumulation_intensity: str = '보통'

    def to_dict(self) -> Dict:
        return {
            'ticker': self.ticker,
            'scrape_date': self.scrape_date,
            'data_source': self.data_source,
            'total_days': self.total_days,
            'institutional_net_buy_60d': self.institutional_net_buy_60d,
            'institutional_net_buy_20d': self.institutional_net_buy_20d,
            'institutional_net_buy_10d': self.institutional_net_buy_10d,
            'institutional_net_buy_5d': self.institutional_net_buy_5d,
            'foreign_net_buy_60d': self.foreign_net_buy_60d,
            'foreign_net_buy_20d': self.foreign_net_buy_20d,
            'foreign_net_buy_10d': self.foreign_net_buy_10d,
            'foreign_net_buy_5d': self.foreign_net_buy_5d,
            'institutional_ratio_20d': self.institutional_ratio_20d,
            'foreign_ratio_20d': self.foreign_ratio_20d,
            'total_volume_20d': self.total_volume_20d,
            'institutional_trend': self.institutional_trend,
            'foreign_trend': self.foreign_trend,
            'supply_demand_index': self.supply_demand_index,
            'supply_demand_stage': self.supply_demand_stage,
            'strong_accumulation': self.strong_accumulation,
            'accumulation_signal': self.accumulation_signal,
            'accumulation_intensity': self.accumulation_intensity,
        }


@dataclass
class VCPSignal:
    """VCP Signal data"""
    ticker: str
    name: str
    signal_date: str
    entry_price: float
    status: str = 'OPEN'
    score: float = 0.0
    contraction_ratio: float = 1.0
    foreign_5d: int = 0
    inst_5d: int = 0
    current_price: float = 0.0
    return_pct: float = 0.0
    exit_price: Optional[float] = None
    exit_date: Optional[str] = None
    hold_days: int = 0
    market: str = ''
