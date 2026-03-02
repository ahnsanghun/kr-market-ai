"""
KR Market Gate - 시장 상태 분석
GREEN / YELLOW / RED 게이트 시스템
"""
import pandas as pd
import numpy as np
import yfinance as yf
from dataclasses import dataclass, field
from typing import Dict, List, Any, Tuple, Optional


@dataclass
class SectorResult:
    name: str
    ticker: str
    score: int
    signal: str
    price: float
    change_1d: float
    rsi: float
    rs_vs_kospi: float


@dataclass
class KRMarketGateResult:
    gate: str           # "GREEN" | "YELLOW" | "RED"
    score: int          # 0-100
    reasons: List[str]
    sectors: List[SectorResult]
    metrics: Dict[str, Any]


KR_SECTORS = {
    "반도체": "091160.KS",
    "2차전지": "305720.KS",
    "자동차": "091170.KS",
    "IT": "102780.KS",
    "은행": "102960.KS",
    "철강": "117680.KS",
    "증권": "102970.KS",
}


def calculate_rsi(series: pd.Series, period: int = 14) -> float:
    """RSI 계산"""
    if len(series) < period + 1:
        return 50.0
    delta = series.diff()
    gain = delta.where(delta > 0, 0).rolling(window=period).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
    rs = gain / loss
    rsi = 100 - (100 / (1 + rs))
    val = rsi.iloc[-1]
    return float(val) if not pd.isna(val) else 50.0


def calculate_macd_signal(series: pd.Series) -> str:
    """MACD 신호"""
    if len(series) < 26:
        return "NEUTRAL"
    ema12 = series.ewm(span=12, adjust=False).mean()
    ema26 = series.ewm(span=26, adjust=False).mean()
    macd_line = ema12 - ema26
    signal_line = macd_line.ewm(span=9, adjust=False).mean()

    if macd_line.iloc[-1] > signal_line.iloc[-1]:
        return "BULLISH"
    return "BEARISH"


def calculate_volume_ratio(volume: pd.Series, period: int = 20) -> float:
    """거래량 비율"""
    if len(volume) < period:
        return 1.0
    avg_vol = volume.rolling(period).mean().iloc[-1]
    return float(volume.iloc[-1] / avg_vol) if avg_vol > 0 else 1.0


def calculate_rs_vs_benchmark(sector_close: pd.Series, bench_close: pd.Series, period: int = 20) -> float:
    """KOSPI 대비 상대강도"""
    if len(sector_close) < period or len(bench_close) < period:
        return 0.0
    sector_ret = (sector_close.iloc[-1] - sector_close.iloc[-period]) / sector_close.iloc[-period]
    bench_ret = (bench_close.iloc[-1] - bench_close.iloc[-period]) / bench_close.iloc[-period]
    return float((sector_ret - bench_ret) * 100)


def calculate_enhanced_score(close: pd.Series, volume: pd.Series, kospi_close: pd.Series = None) -> Tuple[int, str, dict]:
    """종합 점수 계산"""
    if len(close) < 60:
        return 50, "NEUTRAL", {}

    score = 0
    details = {}

    # 1. 추세 정렬 (25점)
    e20 = close.rolling(20).mean()
    e60 = close.rolling(60).mean()
    curr_price = close.iloc[-1]
    curr_e20 = e20.iloc[-1]
    curr_e60 = e60.iloc[-1]

    if curr_price > curr_e20 > curr_e60:
        score += 25
        details['trend'] = '정배열 강세'
    elif curr_price > curr_e20:
        score += 15
        details['trend'] = '단기 상승'
    elif curr_price > curr_e60:
        score += 10
        details['trend'] = '60MA 지지'
    else:
        details['trend'] = '하락추세'

    # 2. RSI (25점)
    rsi = calculate_rsi(close)
    details['rsi'] = round(rsi, 1)
    if 50 <= rsi <= 70:
        score += 25
    elif 40 <= rsi < 50:
        score += 15
    elif 30 <= rsi < 40:
        score += 20
    elif rsi < 30:
        score += 10

    # 3. MACD (20점)
    macd_sig = calculate_macd_signal(close)
    details['macd'] = macd_sig
    if macd_sig == "BULLISH":
        score += 20

    # 4. 거래량 (15점)
    vol_ratio = calculate_volume_ratio(volume)
    details['vol_ratio'] = round(vol_ratio, 2)
    if vol_ratio > 1.2:
        score += 15
    elif vol_ratio > 0.8:
        score += 10

    # 5. 상대강도 (15점)
    if kospi_close is not None and len(kospi_close) >= 20:
        rs = calculate_rs_vs_benchmark(close, kospi_close)
        details['rs_vs_kospi'] = round(rs, 2)
        if rs > 2:
            score += 15
        elif rs > 0:
            score += 10
        elif rs > -2:
            score += 5

    score = int(min(100, max(0, score)))
    signal = "BULLISH" if score >= 70 else ("BEARISH" if score < 40 else "NEUTRAL")
    return score, signal, details


def _extract_series(data: pd.DataFrame, field: str, ticker: str) -> pd.Series:
    """yfinance MultiIndex에서 Series 추출 (단일/다중 ticker 모두 지원)"""
    if data.empty:
        return pd.Series(dtype=float)
    try:
        col_data = data[field]
        if isinstance(col_data, pd.DataFrame):
            # MultiIndex: DataFrame with ticker as column
            if ticker in col_data.columns:
                return col_data[ticker].dropna()
            return col_data.iloc[:, 0].dropna()
        # Series
        return col_data.dropna()
    except Exception:
        return pd.Series(dtype=float)


def run_kr_market_gate() -> KRMarketGateResult:
    """KR 시장 게이트 분석 실행"""
    reasons = []
    sector_results = []

    try:
        # KOSPI 데이터 조회
        kospi_data = yf.download('^KS11', period='3mo', progress=False)
        kosdaq_data = yf.download('^KQ11', period='2d', progress=False)

        kospi_close = _extract_series(kospi_data, 'Close', '^KS11')
        kospi_volume = _extract_series(kospi_data, 'Volume', '^KS11')

        # KOSPI 게이트 점수
        if len(kospi_close) >= 60:
            gate_score, gate_signal, gate_details = calculate_enhanced_score(kospi_close, kospi_volume)
        else:
            gate_score, gate_signal = 50, "NEUTRAL"
            gate_details = {}

        # KOSPI 현재 상태
        kospi_info = {'value': 0, 'change_pct': 0}
        if len(kospi_close) >= 2:
            today_val = float(kospi_close.iloc[-1])
            prev_val = float(kospi_close.iloc[-2])
            kospi_info = {
                'value': round(today_val, 2),
                'change_pct': round((today_val - prev_val) / prev_val * 100, 2)
            }

        # KOSDAQ 현재 상태
        kosdaq_info = {'value': 0, 'change_pct': 0}
        kq_close = _extract_series(kosdaq_data, 'Close', '^KQ11')
        if len(kq_close) >= 2:
            kosdaq_info = {
                'value': round(float(kq_close.iloc[-1]), 2),
                'change_pct': round((float(kq_close.iloc[-1]) - float(kq_close.iloc[-2])) / float(kq_close.iloc[-2]) * 100, 2)
            }

        # 섹터 분석 (각 종목 개별 다운로드)
        for sector_name, sector_ticker in KR_SECTORS.items():
            try:
                sector_data = yf.download(sector_ticker, period='3mo', progress=False)

                if sector_data.empty:
                    continue

                s_close = _extract_series(sector_data, 'Close', sector_ticker)
                s_volume = _extract_series(sector_data, 'Volume', sector_ticker)

                if len(s_close) < 20:
                    continue

                s_score, s_signal, s_details = calculate_enhanced_score(
                    s_close,
                    s_volume if len(s_volume) > 0 else pd.Series(np.ones(len(s_close))),
                    kospi_close if len(kospi_close) >= 20 else None
                )

                change_1d = 0.0
                if len(s_close) >= 2:
                    change_1d = round((float(s_close.iloc[-1]) - float(s_close.iloc[-2])) / float(s_close.iloc[-2]) * 100, 2)

                sector_results.append(SectorResult(
                    name=sector_name,
                    ticker=sector_ticker,
                    score=s_score,
                    signal=s_signal,
                    price=round(float(s_close.iloc[-1]), 2),
                    change_1d=change_1d,
                    rsi=s_details.get('rsi', 50.0),
                    rs_vs_kospi=s_details.get('rs_vs_kospi', 0.0)
                ))
            except Exception as e:
                print(f"Sector {sector_name} error: {e}")

        # 게이트 결정
        if gate_score >= 65:
            gate = "GREEN"
            reasons.append(f"KOSPI 기술적 점수 {gate_score}점 - 매수 환경")
        elif gate_score >= 40:
            gate = "YELLOW"
            reasons.append(f"KOSPI 기술적 점수 {gate_score}점 - 중립 환경")
        else:
            gate = "RED"
            reasons.append(f"KOSPI 기술적 점수 {gate_score}점 - 위험 환경")

        metrics = {
            'kospi': kospi_info,
            'kosdaq': kosdaq_info,
            'gate_details': gate_details,
            'usd_krw': 0,
            'foreign_net': 0
        }

        return KRMarketGateResult(
            gate=gate,
            score=gate_score,
            reasons=reasons,
            sectors=sector_results,
            metrics=metrics
        )

    except Exception as e:
        print(f"Market gate error: {e}")
        return KRMarketGateResult(
            gate="UNKNOWN",
            score=50,
            reasons=[f"분석 오류: {str(e)}"],
            sectors=[],
            metrics={}
        )


def get_market_status() -> Dict:
    """Flask에서 호출하는 편의 함수"""
    result = run_kr_market_gate()

    sectors_list = [
        {
            'name': s.name,
            'ticker': s.ticker,
            'score': s.score,
            'signal': s.signal,
            'price': s.price,
            'change_1d': s.change_1d,
            'rsi': s.rsi,
            'rs_vs_kospi': s.rs_vs_kospi
        }
        for s in result.sectors
    ]

    return {
        'status': result.gate,
        'gate_score': result.score,
        'reasons': result.reasons,
        'sectors': sectors_list,
        'kospi': result.metrics.get('kospi', {}),
        'kosdaq': result.metrics.get('kosdaq', {}),
        'usd_krw': result.metrics.get('usd_krw', 0),
        'foreign_net': result.metrics.get('foreign_net', 0),
        'recommendation': f"시장 상태: {result.gate} ({result.score}점)"
    }
