"""Simple debug script to find the error."""
import sys
sys.path.insert(0, '.')
import traceback
import logging
logging.basicConfig(level=logging.ERROR)  # Only errors

try:
    from datetime import date, time
    from data_loader import DataLoader
    from backtest_engine import BacktestEngine
    from models import BacktestRequest, StrategyConfig, Leg
    
    print('Imports OK')
    
    dl = DataLoader('c:/Users/Sai/Documents/Trading/Data')
    print('DataLoader OK')
    
    engine = BacktestEngine(dl)
    print('Engine OK')
    
    strategy = StrategyConfig(
        name='Test',
        index='Nifty',
        use_vwap_entry=True,
        use_vwap_exit=True,
        legs=[
            Leg(option_type='CE', action='SELL', strike_type='ATM', lots=1, stop_loss_percent=20),
            Leg(option_type='PE', action='SELL', strike_type='ATM', lots=1, stop_loss_percent=20)
        ],
        entry_time=time(9, 22),
        exit_time=time(15, 15)
    )
    print('Strategy OK')
    
    req = BacktestRequest(
        strategy=strategy,
        from_date=date(2025, 12, 1),
        to_date=date(2025, 12, 3)  # Just 3 days
    )
    print('Request OK')
    
    print('Running backtest...')
    result = engine.run_backtest(req)
    print(f'Backtest complete')
    print(f'Success: {result.success}')
    print(f'Trades: {len(result.trades) if result.trades else 0}')
    if not result.success:
        print(f'Message: {result.message}')
    elif result.trades:
        print(f'First trade date: {result.trades[0].date}')

except Exception as e:
    print(f'EXCEPTION: {type(e).__name__}: {e}')
    traceback.print_exc()
