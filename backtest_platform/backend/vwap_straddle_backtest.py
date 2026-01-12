"""
VWAP Short Straddle Backtest Script

Strategy Rules:
1. Trade NIFTY/BANKNIFTY options daily
2. Identify ATM strike based on spot price
3. Sell ATM Call + ATM Put (straddle)
4. Sell only when combined premium < combined VWAP
5. 20% stop-loss on premium (per leg)
6. Exit if combined premium crosses VWAP or SL hits
7. Close all positions before market close

VWAP is calculated on combined straddle premium with combined volume.
"""

import sys
import os
import csv
from datetime import date, time as dt_time, datetime
from pathlib import Path

# Add backend to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from data_loader import DataLoader
from backtest_engine import BacktestEngine
from models import BacktestRequest, StrategyConfig, Leg

# =============================================================================
# CONFIGURATION - Modify these parameters as needed
# =============================================================================

# Index to trade: 'Nifty' or 'BankNifty'
INDEX = 'Nifty'

# Date range for backtest
FROM_DATE = date(2025, 12, 1)
TO_DATE = date(2025, 12, 31)

# Entry and exit times
ENTRY_TIME = dt_time(9, 22)   # Enter at 9:22 AM
EXIT_TIME = dt_time(15, 20)   # Exit at 3:20 PM (before 3:25 PM close)

# Stop-loss percentage on premium
SL_PERCENT = 20  # 20% stop-loss

# Number of lots per leg
LOTS = 1

# Output directory for CSV files
OUTPUT_DIR = Path(__file__).parent / 'results'

# Data directory (parquet files location)
DATA_DIR = 'c:/Users/Sai/Documents/Trading/Data'

# =============================================================================
# SCRIPT EXECUTION
# =============================================================================

def run_backtest():
    """Run the VWAP straddle backtest and export results."""
    
    print('=' * 70)
    print('VWAP SHORT STRADDLE BACKTEST')
    print('=' * 70)
    
    # Print configuration
    print('\n--- Configuration ---')
    print(f'  Index:         {INDEX}')
    print(f'  Date Range:    {FROM_DATE} to {TO_DATE}')
    print(f'  Entry Time:    {ENTRY_TIME}')
    print(f'  Exit Time:     {EXIT_TIME}')
    print(f'  Stop-Loss:     {SL_PERCENT}%')
    print(f'  Lots per leg:  {LOTS}')
    
    # Strategy rules
    print('\n--- Strategy Rules ---')
    print('  1. ATM Strike based on spot price')
    print('  2. Sell ATM CE + ATM PE (straddle)')
    print('  3. Entry only when combined premium < combined VWAP')
    print('  4. Exit on: VWAP cross | 20% SL | EOD')
    print('  5. Combined VWAP uses (CE+PE) premium × min(CE,PE) volume')
    
    # Load data
    print('\n--- Loading Data ---')
    dl = DataLoader(DATA_DIR)
    engine = BacktestEngine(dl)
    
    # Configure strategy
    strategy = StrategyConfig(
        name='VWAP Short Straddle',
        index=INDEX,
        use_vwap_entry=True,
        use_vwap_exit=True,
        legs=[
            Leg(option_type='CE', action='SELL', strike_type='ATM', lots=LOTS, stop_loss_percent=SL_PERCENT),
            Leg(option_type='PE', action='SELL', strike_type='ATM', lots=LOTS, stop_loss_percent=SL_PERCENT)
        ],
        entry_time=ENTRY_TIME,
        exit_time=EXIT_TIME
    )
    
    # Create backtest request
    request = BacktestRequest(
        strategy=strategy,
        from_date=FROM_DATE,
        to_date=TO_DATE
    )
    
    # Run backtest
    print(f'\n--- Running Backtest ---')
    start_time = datetime.now()
    result = engine.run_backtest(request)
    elapsed = (datetime.now() - start_time).total_seconds()
    
    print(f'  Execution time: {elapsed:.2f} seconds')
    print(f'  Success: {result.success}')
    
    if not result.success:
        print(f'\n  ERROR: {result.message}')
        return
    
    # Display results
    print_results(result)
    
    # Export to CSV
    export_to_csv(result)
    
    print('\n' + '=' * 70)
    print('BACKTEST COMPLETE')
    print('=' * 70)


def print_results(result):
    """Print backtest results summary."""
    
    m = result.metrics
    
    print('\n' + '=' * 70)
    print('RESULTS SUMMARY')
    print('=' * 70)
    
    # Overall metrics
    print('\n--- Performance Metrics ---')
    print(f'  Trading Days:      {m.total_trades}')
    print(f'  Winning Days:      {m.winning_trades} ({m.win_rate:.1f}%)')
    print(f'  Losing Days:       {m.losing_trades} ({m.loss_rate:.1f}%)')
    print(f'')
    print(f'  Total P&L:         Rs {m.total_pnl:,.0f}')
    print(f'  Avg Daily P&L:     Rs {m.avg_daily_pnl:,.0f}')
    print(f'  Avg Profit:        Rs {m.avg_profit:,.0f}')
    print(f'  Avg Loss:          Rs {m.avg_loss:,.0f}')
    print(f'  Max Profit:        Rs {m.max_profit:,.0f}')
    print(f'  Max Loss:          Rs {m.max_loss:,.0f}')
    
    # Drawdown
    print('\n--- Risk Metrics ---')
    print(f'  Max Drawdown:      Rs {m.max_drawdown:,.0f} ({m.max_drawdown_percent:.1f}%)')
    print(f'  Estimated Margin:  Rs {m.estimated_margin:,.0f}')
    print(f'  Max Win Streak:    {m.max_winning_streak} days')
    print(f'  Max Loss Streak:   {m.max_losing_streak} days')
    
    # ROI calculation
    if m.estimated_margin > 0:
        roi = (m.total_pnl / m.estimated_margin) * 100
        print(f'  ROI on Margin:     {roi:.1f}%')
    
    # Exit reason breakdown
    exit_reasons = {}
    for trade in result.trades:
        for leg in trade.leg_details:
            reason = leg.get('exit_reason', 'unknown')
            exit_reasons[reason] = exit_reasons.get(reason, 0) + 1
    
    print('\n--- Exit Reason Breakdown ---')
    for reason, count in sorted(exit_reasons.items(), key=lambda x: -x[1]):
        pct = count / (len(result.trades) * 2) * 100  # 2 legs per trade
        print(f'  {reason:15s}: {count:3d} ({pct:.1f}%)')
    
    # Day-wise P&L
    if m.day_wise_pnl:
        print('\n--- Day-wise P&L ---')
        weekday_order = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday']
        for day in weekday_order:
            if day in m.day_wise_pnl:
                pnl = m.day_wise_pnl[day]
                print(f'  {day:12s}: Rs {pnl:>10,.0f}')
    
    # Month-wise P&L
    if m.month_wise_pnl:
        print('\n--- Month-wise P&L ---')
        for month, pnl in sorted(m.month_wise_pnl.items()):
            print(f'  {month}: Rs {pnl:>10,.0f}')
    
    # Sample trades
    if result.trades:
        print('\n--- Sample Trades (First 3) ---')
        for i, trade in enumerate(result.trades[:3]):
            print(f'\n  Trade {i+1}: {trade.date}')
            print(f'    Entry: {trade.entry_time} | Exit: {trade.exit_time}')
            print(f'    Combined Premium: Entry={trade.entry_premium:.2f} | Exit={trade.exit_premium:.2f}')
            print(f'    P&L: Rs {trade.pnl:,.0f} | Exit Reason: {trade.exit_reason}')
            
            for leg in trade.leg_details:
                opt_type = leg.get('option_type', '?')
                strike = leg.get('strike', 0)
                entry_p = leg.get('entry_price', 0)
                exit_p = leg.get('exit_price', 0)
                sl_p = leg.get('sl_price', 0)
                leg_reason = leg.get('exit_reason', '?')
                print(f'      {opt_type} {strike}: Entry={entry_p:.2f} SL={sl_p:.2f} Exit={exit_p:.2f} ({leg_reason})')


def export_to_csv(result):
    """Export trades to CSV file."""
    
    # Create output directory if needed
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    
    # Generate filename with timestamp
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    filename = OUTPUT_DIR / f'vwap_straddle_{INDEX.lower()}_{FROM_DATE}_{TO_DATE}_{timestamp}.csv'
    
    # Write trades to CSV
    with open(filename, 'w', newline='') as f:
        writer = csv.writer(f)
        
        # Header
        writer.writerow([
            'Date', 'Entry Time', 'Exit Time',
            'CE Strike', 'CE Entry', 'CE Exit', 'CE SL', 'CE Exit Reason',
            'PE Strike', 'PE Entry', 'PE Exit', 'PE SL', 'PE Exit Reason',
            'Combined Entry', 'Combined Exit',
            'P&L Points', 'P&L (Rs )', 'Overall Exit Reason'
        ])
        
        # Data rows
        for trade in result.trades:
            ce_leg = None
            pe_leg = None
            
            for leg in trade.leg_details:
                if leg.get('option_type') == 'CE':
                    ce_leg = leg
                elif leg.get('option_type') == 'PE':
                    pe_leg = leg
            
            row = [
                trade.date.isoformat(),
                trade.entry_time,
                trade.exit_time,
                ce_leg.get('strike', '') if ce_leg else '',
                f"{ce_leg.get('entry_price', 0):.2f}" if ce_leg else '',
                f"{ce_leg.get('exit_price', 0):.2f}" if ce_leg else '',
                f"{ce_leg.get('sl_price', 0):.2f}" if ce_leg else '',
                ce_leg.get('exit_reason', '') if ce_leg else '',
                pe_leg.get('strike', '') if pe_leg else '',
                f"{pe_leg.get('entry_price', 0):.2f}" if pe_leg else '',
                f"{pe_leg.get('exit_price', 0):.2f}" if pe_leg else '',
                f"{pe_leg.get('sl_price', 0):.2f}" if pe_leg else '',
                pe_leg.get('exit_reason', '') if pe_leg else '',
                f"{trade.entry_premium:.2f}",
                f"{trade.exit_premium:.2f}",
                f"{trade.pnl_points:.2f}",
                f"{trade.pnl:.0f}",
                trade.exit_reason
            ]
            writer.writerow(row)
    
    print(f'\n--- CSV Export ---')
    print(f'  Trades exported to: {filename}')
    print(f'  Total rows: {len(result.trades)}')


if __name__ == '__main__':
    run_backtest()
