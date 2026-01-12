"""
Quick verification test for the optimized backtest engine.
"""
import time
import sys
sys.path.insert(0, '.')

from data_loader import DataLoader
from backtest_engine import BacktestEngine
from models import BacktestRequest, StrategyConfig, Leg
from datetime import date, time as dt_time

print('Loading data...')
dl = DataLoader('c:/Users/Sai/Documents/Trading/Data')

print('Creating engine...')
engine = BacktestEngine(dl)

# Quick test: Just 5 days
print('\n=== QUICK TEST: 5 days with per-leg SL% ===')
strategy = StrategyConfig(
    name='Test Straddle',
    index='Nifty',
    legs=[
        Leg(option_type='CE', action='SELL', strike_type='ATM', lots=1, stop_loss_percent=25),
        Leg(option_type='PE', action='SELL', strike_type='ATM', lots=1, stop_loss_percent=25)
    ],
    entry_time=dt_time(9, 22),
    exit_time=dt_time(15, 15)
)

request = BacktestRequest(
    strategy=strategy,
    from_date=date(2025, 12, 1),
    to_date=date(2025, 12, 5)
)

start = time.time()
result = engine.run_backtest(request)
elapsed = time.time() - start

print(f'Time elapsed: {elapsed:.2f} seconds')
print(f'Trading days: {len(result.trades)}')
print(f'Success: {result.success}')

if result.trades:
    print(f'\nFirst trade details:')
    trade = result.trades[0]
    print(f'  Date: {trade.date}')
    print(f'  Entry: {trade.entry_time}')
    print(f'  Exit: {trade.exit_time}')
    print(f'  P&L: Rs {trade.pnl:,.0f}')
    print(f'  Exit Reason: {trade.exit_reason}')
    print(f'\n  Leg details:')
    for i, leg in enumerate(trade.leg_details):
        print(f'    Leg {i+1}: {leg.get("option_type")} {leg.get("strike")}')
        print(f'      Entry: Rs {leg.get("entry_price"):.2f} at {leg.get("entry_time")}')
        print(f'      Exit: Rs {leg.get("exit_price"):.2f} at {leg.get("exit_time")}')
        print(f'      SL Price: {leg.get("sl_price")}')
        print(f'      Exit Reason: {leg.get("exit_reason")}')

print('\n=== TEST COMPLETE ===')
