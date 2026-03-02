#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
KR Market Scheduler
자동 데이터 업데이트 스케줄러
"""
import os
import sys
import time
import signal
import logging
import subprocess
from datetime import datetime

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')


class Config:
    """스케줄러 설정"""
    BASE_DIR = os.environ.get('KR_MARKET_DIR', os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    DATA_DIR = os.path.join(BASE_DIR, 'kr_market')

    # 스케줄 시간 (KST)
    PRICE_UPDATE_TIME = '16:00'
    INST_UPDATE_TIME = '16:10'
    SIGNAL_SCAN_TIME = '16:20'
    REPORT_TIME = '16:30'

    # 타임아웃
    PRICE_TIMEOUT = 600
    INST_TIMEOUT = 600
    SIGNAL_TIMEOUT = 300

    PYTHON_PATH = sys.executable


def run_command(cmd: list, name: str, timeout: int = 300) -> bool:
    """명령어 실행"""
    logger.info(f"🔄 {name} 시작...")
    try:
        result = subprocess.run(
            cmd,
            timeout=timeout,
            capture_output=True,
            text=True
        )
        if result.returncode == 0:
            logger.info(f"✅ {name} 완료")
            return True
        else:
            logger.error(f"❌ {name} 실패: {result.stderr[:200]}")
            return False
    except subprocess.TimeoutExpired:
        logger.error(f"⏰ {name} 타임아웃 ({timeout}s)")
        return False
    except Exception as e:
        logger.error(f"❌ {name} 오류: {e}")
        return False


def update_daily_prices():
    """일별 가격 데이터 업데이트"""
    script = f"""
import sys
sys.path.insert(0, '{Config.BASE_DIR}')
from kr_market.scripts.create_complete_daily_prices import main
main()
"""
    return run_command(
        [Config.PYTHON_PATH, '-c', script],
        'Daily price update',
        timeout=Config.PRICE_TIMEOUT
    )


def run_vcp_signal_scan():
    """VCP 시그널 스캔"""
    return run_command(
        [Config.PYTHON_PATH, '-m', 'kr_market.signal_tracker'],
        'VCP signal scan',
        timeout=Config.SIGNAL_TIMEOUT
    )


def generate_daily_report():
    """일일 리포트 생성"""
    logger.info("📊 일일 리포트 생성...")
    try:
        import pandas as pd
        import json

        signals_path = os.path.join(Config.DATA_DIR, 'signals_log.csv')
        if not os.path.exists(signals_path):
            logger.warning("signals_log.csv 없음")
            return False

        df = pd.read_csv(signals_path, encoding='utf-8-sig')
        open_signals = df[df['status'] == 'OPEN']

        report = {
            'date': datetime.now().strftime('%Y-%m-%d'),
            'open_signals': len(open_signals),
            'total_signals': len(df),
            'generated_at': datetime.now().isoformat()
        }

        report_path = os.path.join(Config.DATA_DIR, 'data', 'daily_report.json')
        os.makedirs(os.path.dirname(report_path), exist_ok=True)

        with open(report_path, 'w', encoding='utf-8') as f:
            json.dump(report, f, ensure_ascii=False, indent=2)

        logger.info(f"✅ 일일 리포트 저장: {report_path}")
        return True
    except Exception as e:
        logger.error(f"❌ 리포트 생성 오류: {e}")
        return False


class Scheduler:
    """메인 스케줄러"""

    def __init__(self):
        self.running = True
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)

    def _signal_handler(self, signum, frame):
        logger.info("🛑 스케줄러 종료 신호 받음")
        self.running = False

    def _should_run(self, target_time: str) -> bool:
        """지정 시간에 실행 여부 확인"""
        now = datetime.now()
        target_h, target_m = map(int, target_time.split(':'))
        return now.hour == target_h and now.minute == target_m

    def run(self):
        """스케줄러 루프"""
        logger.info("⏰ KR Market Scheduler 시작")

        last_run = {}

        while self.running:
            now = datetime.now()
            today_key = now.strftime('%Y-%m-%d')
            is_weekday = now.weekday() < 5

            if is_weekday:
                for time_str, task_name, task_fn in [
                    (Config.PRICE_UPDATE_TIME, 'price', update_daily_prices),
                    (Config.SIGNAL_SCAN_TIME, 'signal', run_vcp_signal_scan),
                    (Config.REPORT_TIME, 'report', generate_daily_report),
                ]:
                    run_key = f"{today_key}_{task_name}"
                    if self._should_run(time_str) and run_key not in last_run:
                        task_fn()
                        last_run[run_key] = True

            time.sleep(30)


def run_all_now():
    """즉시 모든 태스크 실행"""
    logger.info("🚀 즉시 실행 모드")
    run_vcp_signal_scan()
    generate_daily_report()


if __name__ == '__main__':
    if '--now' in sys.argv:
        run_all_now()
    elif '--signals' in sys.argv:
        run_vcp_signal_scan()
    elif '--report' in sys.argv:
        generate_daily_report()
    else:
        scheduler = Scheduler()
        scheduler.run()
