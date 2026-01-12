"""
Performance test for the optimized backtest engine.
"""
import time
import sys
sys.path.insert(0, '.')

from data_loader import OptimizedDataLoader
from backtest_engine import BacktestEngine
from models import BacktestRequest, StrategyConfig, Leg
from datetime import date, time as dt_time

print('='*60)
print('PYALGOMATE-STYLE OPTIMIZATION TEST')
print('='*60)

print('\nLoading and indexing data...')
start_load = time.time()
dl = OptimizedDataLoader('c:/Users/Sai/Documents/Trading/Data')
engine = BacktestEngine(dl)

# Warm up - trigger initial load
_ = dl.get_trading_dates('Nifty')
load_time = time.time() - start_load
print(f'Initial data load: {load_time:.2f}s')

# Test 1: 5 days
print('\n--- TEST 1: 5 days with 25% per-leg SL ---')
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

print(f'Time: {elapsed:.2f}s for {len(result.trades)} days')
print(f'Speed: {elapsed/len(result.trades):.2f}s per day' if result.trades else 'No trades')
print(f'P&L: Rs {result.metrics.total_pnl:,.0f}')

# Test 2: Full month
print('\n--- TEST 2: Full December (22 days) ---')
request_full = BacktestRequest(
    strategy=strategy,
    from_date=date(2025, 12, 1),
    to_date=date(2025, 12, 31)
)

start = time.time()
result_full = engine.run_backtest(request_full)
elapsed_full = time.time() - start

print(f'Time: {elapsed_full:.2f}s for {len(result_full.trades)} days')
print(f'Speed: {elapsed_full/len(result_full.trades):.2f}s per day' if result_full.trades else 'No trades')
print(f'P&L: Rs {result_full.metrics.total_pnl:,.0f}')
print(f'Win Rate: {result_full.metrics.win_rate:.1f}%')

# Show sample trade
if result_full.trades:
    trade = result_full.trades[0]
    print(f'\nSample trade (Dec 1):')
    for leg in trade.leg_details:
        print(f'  {leg["option_type"]} {leg["strike"]}: Entry Rs{leg["entry_price"]:.2f} -> Exit Rs{leg["exit_price"]:.2f} ({leg["exit_reason"]})')

print('\n' + '='*60)
print('PERFORMANCE COMPARISON')
print('='*60)
print(f'Previous: ~2 min/day (531s for 5 days)')
print(f'Optimized: {elapsed_full/len(result_full.trades):.2f}s/day ({elapsed_full:.1f}s for {len(result_full.trades)} days)')
if result_full.trades:
    speedup = 106.28 / (elapsed_full/len(result_full.trades))
    print(f'Speedup: ~{speedup:.0f}x faster!')
