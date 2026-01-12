"""
Test script for VWAP-filtered short straddle strategy.
Tests entry filter (premium < VWAP) and exit condition (close > VWAP or 20% SL).
"""
import time
import sys
sys.path.insert(0, '.')

from data_loader import DataLoader
from backtest_engine import BacktestEngine
from models import BacktestRequest, StrategyConfig, Leg
from datetime import date, time as dt_time

print('=' * 60)
print('VWAP SHORT STRADDLE STRATEGY BACKTEST')
print('=' * 60)

print('\nLoading data...')
dl = DataLoader('c:/Users/Sai/Documents/Trading/Data')

print('Creating engine...')
engine = BacktestEngine(dl)

# Configure VWAP straddle strategy
print('\n--- Strategy Configuration ---')
print('• Index: NIFTY')
print('• ATM Strike: Based on spot price')
print('• Position: Sell ATM CE + ATM PE')
print('• Entry Filter: Only when premium < VWAP')
print('• Stop-Loss: 20% on premium')
print('• Exit Condition: Price crosses VWAP OR SL hits')
print('• EOD Exit: 15:15')

strategy = StrategyConfig(
    name='VWAP Short Straddle',
    index='Nifty',
    use_vwap_entry=True,
    use_vwap_exit=True,
    legs=[
        Leg(option_type='CE', action='SELL', strike_type='ATM', lots=1, stop_loss_percent=20),
        Leg(option_type='PE', action='SELL', strike_type='ATM', lots=1, stop_loss_percent=20)
    ],
    entry_time=dt_time(9, 22),
    exit_time=dt_time(15, 15)
)

# Run backtest for available dates
request = BacktestRequest(
    strategy=strategy,
    from_date=date(2025, 12, 1),
    to_date=date(2025, 12, 31)
)

print(f'\n--- Running Backtest: {request.from_date} to {request.to_date} ---')
start = time.time()
result = engine.run_backtest(request)
elapsed = time.time() - start

print(f'\nExecution time: {elapsed:.2f} seconds')
print(f'Success: {result.success}')

if not result.success:
    print(f'Error: {result.message}')
else:
    print(f'\n--- Results Summary ---')
    print(f'Trading days: {len(result.trades)}')
    print(f'Total P&L: Rs {result.metrics.total_pnl:,.0f}')
    print(f'Win Rate: {result.metrics.win_rate:.1f}%')
    print(f'Avg Daily P&L: Rs {result.metrics.avg_daily_pnl:,.0f}')
    print(f'Max Drawdown: Rs {result.metrics.max_drawdown:,.0f}')
    
    # Exit reason breakdown
    exit_reasons = {}
    for trade in result.trades:
        for leg in trade.leg_details:
            reason = leg.get('exit_reason', 'unknown')
            exit_reasons[reason] = exit_reasons.get(reason, 0) + 1
    
    print(f'\n--- Exit Reason Breakdown ---')
    for reason, count in sorted(exit_reasons.items(), key=lambda x: -x[1]):
        print(f'  {reason}: {count}')
    
    # Sample trade details
    if result.trades:
        print(f'\n--- Sample Trade (First Day) ---')
        trade = result.trades[0]
        print(f'Date: {trade.date}')
        print(f'Entry: {trade.entry_time} | Exit: {trade.exit_time}')
        print(f'P&L: Rs {trade.pnl:,.0f} | Exit Reason: {trade.exit_reason}')
        
        # Combined premium calculation
        combined_entry = sum(leg.get('entry_price', 0) for leg in trade.leg_details)
        combined_exit = sum(leg.get('exit_price', 0) for leg in trade.leg_details)
        print(f'\nCombined Premium: Entry={combined_entry:.2f} | Exit={combined_exit:.2f}')
        
        for i, leg in enumerate(trade.leg_details):
            print(f'\n  Leg {i+1}: {leg.get("option_type")} {leg.get("strike")}')
            print(f'    Entry: Rs {leg.get("entry_price"):.2f}')
            print(f'    Exit: Rs {leg.get("exit_price"):.2f} at {leg.get("exit_time")}')
            print(f'    SL Price: {leg.get("sl_price"):.2f}')
            print(f'    Exit Reason: {leg.get("exit_reason")}')

print('\n' + '=' * 60)
print('TEST COMPLETE')
print('=' * 60)
