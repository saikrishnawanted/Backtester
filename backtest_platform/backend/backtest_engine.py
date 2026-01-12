"""
High-performance backtesting engine using PyAlgoMate-inspired optimizations.

Key optimizations:
1. Pre-indexed O(1) bar lookup
2. Single-pass timestamp iteration  
3. Pre-calculated SL/target thresholds
"""

import pandas as pd
import numpy as np
from datetime import datetime, date, time, timedelta
from typing import List, Optional, Dict, Tuple
from dataclasses import dataclass, field
import logging

from data_loader import OptimizedDataLoader, TickerParser, NIFTY_LOT_SIZE, NIFTY_STRIKE_INTERVAL
from models import (
    StrategyConfig, Leg, BacktestRequest, BacktestResponse,
    TradeResult, MetricsResult, OptionType, ActionType, StrikeType
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class LegPosition:
    """Represents an active leg position."""
    leg_config: Leg
    ticker: str
    strike: int
    entry_price: float
    entry_time: datetime
    current_price: float
    
    # Pre-calculated thresholds
    sl_price: Optional[float] = None
    target_price: Optional[float] = None
    
    exit_price: Optional[float] = None
    exit_time: Optional[datetime] = None
    exit_reason: Optional[str] = None
    
    # VWAP tracking
    entry_vwap: Optional[float] = None
    current_vwap: Optional[float] = None
    
    # Pre-indexed bars for this leg: {datetime: bar_dict}
    bars: Dict[datetime, dict] = field(default_factory=dict)
    
    @property
    def is_closed(self) -> bool:
        return self.exit_price is not None
    
    def get_pnl_points(self) -> float:
        exit_p = self.exit_price if self.exit_price else self.current_price
        if self.leg_config.action == ActionType.SELL:
            return self.entry_price - exit_p
        else:
            return exit_p - self.entry_price
    
    def get_pnl(self, lot_size: int) -> float:
        return self.get_pnl_points() * lot_size * self.leg_config.lots


@dataclass
class DayTrade:
    """Represents a day's trade with all legs."""
    trading_date: date
    entry_time: datetime
    exit_time: Optional[datetime] = None
    legs: List[LegPosition] = field(default_factory=list)
    exit_reason: str = 'time'
    lot_size: int = NIFTY_LOT_SIZE
    
    # Combined straddle VWAP tracking
    entry_combined_vwap: Optional[float] = None
    current_combined_vwap: Optional[float] = None
    entry_combined_premium: Optional[float] = None
    
    # Intraday PnL snapshots for minute-by-minute chart
    intraday_pnl: List[dict] = field(default_factory=list)
    
    @property
    def total_entry_premium(self) -> float:
        total = 0.0
        for leg in self.legs:
            if leg.leg_config.action == ActionType.SELL:
                total += leg.entry_price * leg.leg_config.lots
            else:
                total -= leg.entry_price * leg.leg_config.lots
        return total
    
    @property
    def total_exit_premium(self) -> float:
        total = 0.0
        for leg in self.legs:
            exit_p = leg.exit_price if leg.exit_price else leg.current_price
            if leg.leg_config.action == ActionType.SELL:
                total += exit_p * leg.leg_config.lots
            else:
                total -= exit_p * leg.leg_config.lots
        return total
    
    @property
    def total_pnl_points(self) -> float:
        return sum(leg.get_pnl_points() for leg in self.legs)
    
    @property
    def total_pnl(self) -> float:
        return sum(leg.get_pnl(self.lot_size) for leg in self.legs)


class BacktestEngine:
    """
    High-performance backtesting engine.
    
    Optimizations:
    1. Pre-loads and indexes all required bar data before simulation
    2. Single-pass through timestamps with O(1) bar lookup
    3. Pre-calculates SL/target price thresholds
    """
    
    def __init__(self, data_loader: OptimizedDataLoader):
        self.data_loader = data_loader
    
    def run_backtest(self, request: BacktestRequest, progress_callback=None) -> BacktestResponse:
        """Run a complete backtest."""
        strategy = request.strategy
        
        # Lazy load only the months needed for this date range
        if progress_callback:
            progress_callback(0, 100, "Loading data...")
            
        self.data_loader.load_for_date_range(strategy.index, request.from_date, request.to_date)
        
        # Get trading dates in range
        all_dates = self.data_loader.get_trading_dates(strategy.index)
        trading_dates = [d for d in all_dates if request.from_date <= d <= request.to_date]
        
        if not trading_dates:
            return BacktestResponse(
                success=False,
                message=f'No trading dates found between {request.from_date} and {request.to_date}'
            )
        
        logger.info(f'Running backtest for {len(trading_dates)} trading days')
        
        lot_size = strategy.lot_size or NIFTY_LOT_SIZE
        trades: List[TradeResult] = []
        
        total_days = len(trading_dates)
        for i, trading_date in enumerate(trading_dates):
            # Emit progress
            if progress_callback:
                # Calculate progress percentage (0-95%, leaving last 5% for metrics)
                pct = int((i / total_days) * 95)
                progress_callback(pct, 100, f"Simulating {trading_date}")

            try:
                day_trade = self._simulate_day(strategy, trading_date, lot_size)
                if day_trade:
                    trades.append(self._convert_to_trade_result(day_trade))
                    if (i + 1) % 5 == 0:
                        logger.info(f'Processed {i+1}/{len(trading_dates)} days')
            except Exception as e:
                logger.error(f'Error simulating {trading_date}: {e}')
                continue
        
        if progress_callback:
            progress_callback(95, 100, "Calculating metrics...")
        
        trades.sort(key=lambda t: t.date)
        
        if not trades:
            return BacktestResponse(success=False, message='No trades could be executed')
        
        metrics = self._calculate_metrics(trades, lot_size)
        equity_curve = self._build_equity_curve(trades)
        
        if progress_callback:
            progress_callback(100, 100, "Backtest complete!")
        
        return BacktestResponse(
            success=True,
            from_date=request.from_date,
            to_date=request.to_date,
            trades=trades,
            metrics=metrics,
            equity_curve=equity_curve
        )
    
    def _parse_time_str(self, time_str: Optional[str]) -> Optional[time]:
        if not time_str:
            return None
        try:
            parts = time_str.split(':')
            if len(parts) == 2:
                return time(int(parts[0]), int(parts[1]))
            elif len(parts) == 3:
                return time(int(parts[0]), int(parts[1]), int(parts[2]))
        except:
            pass
        return None
    
    def _get_leg_entry_time(self, leg: Leg, strategy: StrategyConfig) -> time:
        leg_time = self._parse_time_str(leg.entry_time)
        return leg_time if leg_time else strategy.entry_time
    
    def _get_leg_exit_time(self, leg: Leg, strategy: StrategyConfig) -> time:
        leg_time = self._parse_time_str(leg.exit_time)
        return leg_time if leg_time else strategy.exit_time
    
    def _calculate_combined_vwap(
        self,
        strategy: StrategyConfig,
        legs: List[LegPosition],
        trading_date: date,
        start_time: time,
        end_time: time
    ) -> Optional[float]:
        """
        Calculate combined VWAP for a straddle from start_time to end_time.
        Combined VWAP = Σ[(CE+PE premium) × min(CE,PE volume)] / Σ[min(CE,PE volume)]
        """
        if len(legs) < 2:
            return None
        
        # Get minute bars for each leg from market open to entry time
        leg_bars_list = []
        for leg in legs:
            opt_type = leg.leg_config.option_type.value if hasattr(leg.leg_config.option_type, 'value') else leg.leg_config.option_type
            
            # Parse the ticker to get expiry code properly
            parsed = TickerParser.parse_fast(leg.ticker)
            if not parsed or parsed.get('is_spot'):
                return None
            expiry_code = parsed['expiry_code']  # e.g., 'D02' for December 2nd
            
            # Get minute bars
            bars = self.data_loader.get_option_minute_bars(
                strategy.index, trading_date, expiry_code, leg.strike, opt_type,
                start_time=start_time, end_time=end_time
            )
            if len(bars) == 0:
                return None
            leg_bars_list.append(bars.set_index('Date/Time'))
        
        # Combine bars by timestamp
        ce_bars = leg_bars_list[0]  # Assume first leg is CE
        pe_bars = leg_bars_list[1]  # Assume second leg is PE
        
        # Get common timestamps
        common_times = ce_bars.index.intersection(pe_bars.index)
        if len(common_times) == 0:
            return None
        
        # Calculate combined VWAP
        cum_price_volume = 0.0
        cum_volume = 0.0
        
        for ts in common_times:
            ce_close = ce_bars.loc[ts, 'Close']
            pe_close = pe_bars.loc[ts, 'Close']
            ce_vol = ce_bars.loc[ts, 'Volume']
            pe_vol = pe_bars.loc[ts, 'Volume']
            
            combined_premium = ce_close + pe_close
            combined_volume = min(ce_vol, pe_vol)  # Use min to ensure liquidity in both
            
            if combined_volume > 0:
                cum_price_volume += combined_premium * combined_volume
                cum_volume += combined_volume
        
        if cum_volume == 0:
            return None
        
        return cum_price_volume / cum_volume
    
    def _simulate_day(self, strategy: StrategyConfig, trading_date: date, lot_size: int) -> Optional[DayTrade]:
        """Simulate a single trading day with optimized bar lookup."""
        
        # Get expiry
        expiry_code = self.data_loader.get_nearest_expiry(strategy.index, trading_date)
        if not expiry_code:
            return None
        
        # Get spot price at entry
        spot_price = self.data_loader.get_spot_at_time(
            strategy.index, trading_date, strategy.entry_time
        )
        if spot_price is None:
            return None
        
        atm_strike = self.data_loader.get_atm_strike(spot_price)
        
        # Create day trade
        entry_dt = datetime.combine(trading_date, strategy.entry_time)
        day_trade = DayTrade(
            trading_date=trading_date,
            entry_time=entry_dt,
            lot_size=lot_size
        )
        
        # Initialize legs with pre-loaded indexed bars
        for leg in strategy.legs:
            try:
                leg_position = self._init_leg_with_bars(
                    strategy, leg, trading_date, expiry_code, atm_strike
                )
                if leg_position:
                    day_trade.legs.append(leg_position)
            except Exception as e:
                logger.error(f'Error initializing leg: {e}')
        
        if not day_trade.legs:
            return None
        
        # Combined VWAP entry check: calculate entry combined premium
        if strategy.use_vwap_entry and len(day_trade.legs) >= 2:
            # Calculate combined entry premium
            combined_entry_premium = sum(leg.entry_price for leg in day_trade.legs)
            
            # Calculate combined VWAP from market open (9:15) to entry time
            combined_vwap = self._calculate_combined_vwap(
                strategy, day_trade.legs, trading_date, 
                time(9, 15), strategy.entry_time
            )
            
            if combined_vwap is not None:
                day_trade.entry_combined_vwap = combined_vwap
                day_trade.entry_combined_premium = combined_entry_premium
                
                # Skip entry if combined premium >= combined VWAP
                if combined_entry_premium >= combined_vwap:
                    logger.debug(f'{trading_date}: Skip entry - premium {combined_entry_premium:.2f} >= VWAP {combined_vwap:.2f}')
                    return None
        
        # Run optimized single-pass simulation
        self._simulate_single_pass(strategy, day_trade)
        
        return day_trade
    
    def _init_leg_with_bars(
        self,
        strategy: StrategyConfig,
        leg: Leg,
        trading_date: date,
        expiry_code: str,
        atm_strike: int
    ) -> Optional[LegPosition]:
        """Initialize leg and pre-load all its bars into an indexed dict."""
        
        opt_type = leg.option_type.value if hasattr(leg.option_type, 'value') else leg.option_type
        strike_type = leg.strike_type.value if hasattr(leg.strike_type, 'value') else leg.strike_type
        
        strike = self.data_loader.get_strike_for_type(atm_strike, strike_type, opt_type)
        
        leg_entry_time = self._get_leg_entry_time(leg, strategy)
        leg_exit_time = self._get_leg_exit_time(leg, strategy)
        
        # Get pre-indexed bars with VWAP if needed
        include_vwap = strategy.use_vwap_entry or strategy.use_vwap_exit
        bars = self.data_loader.get_option_bars_indexed(
            strategy.index, trading_date, expiry_code, strike, opt_type,
            start_time=leg_entry_time, end_time=leg_exit_time,
            include_vwap=include_vwap
        )
        
        if not bars:
            return None
        
        # Get entry price from first bar (no per-leg VWAP filter - combined VWAP is checked at day level)
        first_dt = min(bars.keys())
        entry_price = bars[first_dt]['close']
        
        # Calculate SL/target thresholds
        sl_price = None
        target_price = None
        action = leg.action.value if hasattr(leg.action, 'value') else leg.action
        
        if leg.stop_loss_percent:
            pct = leg.stop_loss_percent / 100.0
            if action == 'SELL':
                sl_price = entry_price * (1 + pct)
            else:
                sl_price = entry_price * (1 - pct)
        
        if leg.target_profit_percent:
            pct = leg.target_profit_percent / 100.0
            if action == 'SELL':
                target_price = entry_price * (1 - pct)
            else:
                target_price = entry_price * (1 + pct)
        
        # Build ticker for reference
        month_code = expiry_code[0]
        day = int(expiry_code[1:])
        month = TickerParser.MONTH_CODES.get(month_code, trading_date.month)
        expiry_date = date(trading_date.year, month, day)
        ticker = TickerParser.build_ticker(strategy.index.upper(), expiry_date, strike, opt_type)
        
        return LegPosition(
            leg_config=leg,
            ticker=ticker,
            strike=strike,
            entry_price=entry_price,
            entry_time=datetime.combine(trading_date, leg_entry_time),
            current_price=entry_price,
            sl_price=sl_price,
            target_price=target_price,
            bars=bars  # Pre-indexed bars for O(1) lookup!
        )
    
    def _simulate_single_pass(self, strategy: StrategyConfig, day_trade: DayTrade):
        """
        Single-pass simulation through all timestamps.
        Uses pre-indexed bars for O(1) lookup at each timestamp.
        Combined VWAP is calculated on (CE + PE) premium with combined volume.
        """
        
        # Collect all unique timestamps from all legs
        all_timestamps = set()
        for leg in day_trade.legs:
            all_timestamps.update(leg.bars.keys())
        
        if not all_timestamps:
            day_trade.exit_reason = 'no_data'
            return
        
        # Sort timestamps for chronological iteration
        sorted_timestamps = sorted(all_timestamps)
        
        # Combined VWAP tracking for straddle
        cum_price_volume = 0.0
        cum_volume = 0.0
        is_first_bar = True
        
        # Single pass through all timestamps
        for ts in sorted_timestamps:
            # Calculate combined premium and volume for this bar
            combined_premium = 0.0
            combined_volume = float('inf')  # Use min volume across legs
            all_legs_have_bar = True
            
            for leg in day_trade.legs:
                bar = leg.bars.get(ts)
                if bar is None:
                    all_legs_have_bar = False
                    break
                combined_premium += bar['close']
                combined_volume = min(combined_volume, bar.get('volume', 0))
            
            # Update combined VWAP if all legs have bars
            if all_legs_have_bar and combined_volume > 0 and combined_volume != float('inf'):
                # Typical price for combined = combined premium
                cum_price_volume += combined_premium * combined_volume
                cum_volume += combined_volume
                current_combined_vwap = cum_price_volume / cum_volume if cum_volume > 0 else combined_premium
                day_trade.current_combined_vwap = current_combined_vwap
                
                if is_first_bar:
                    day_trade.entry_combined_vwap = current_combined_vwap
                    day_trade.entry_combined_premium = combined_premium
                    is_first_bar = False
                
                # VWAP entry check: combined premium must be below VWAP for shorts
                if strategy.use_vwap_entry and is_first_bar:
                    # Already handled above, entry_combined_vwap is set
                    pass
            
            # Check VWAP exit condition on combined premium
            if strategy.use_vwap_exit and day_trade.current_combined_vwap is not None and all_legs_have_bar:
                if combined_premium > day_trade.current_combined_vwap:
                    # Combined premium crossed above VWAP, exit all legs
                    self._close_all_legs(day_trade, ts, 'vwap_cross')
                    return
            
            # Update prices and check per-leg conditions
            for leg in day_trade.legs:
                if leg.is_closed:
                    continue
                
                # O(1) lookup!
                bar = leg.bars.get(ts)
                if bar is None:
                    continue
                
                high = bar['high']
                low = bar['low']
                close = bar['close']
                
                leg.current_price = close
                
                leg_action = leg.leg_config.action.value if hasattr(leg.leg_config.action, 'value') else leg.leg_config.action
                leg_exit_time = self._get_leg_exit_time(leg.leg_config, strategy)
                
                # Check per-leg SL
                if leg.sl_price is not None:
                    if leg_action == 'SELL' and high >= leg.sl_price:
                        leg.exit_price = leg.sl_price
                        leg.exit_time = ts
                        leg.exit_reason = 'leg_sl'
                        continue
                    elif leg_action == 'BUY' and low <= leg.sl_price:
                        leg.exit_price = leg.sl_price
                        leg.exit_time = ts
                        leg.exit_reason = 'leg_sl'
                        continue
                
                # Check per-leg target
                if leg.target_price is not None:
                    if leg_action == 'SELL' and low <= leg.target_price:
                        leg.exit_price = leg.target_price
                        leg.exit_time = ts
                        leg.exit_reason = 'leg_target'
                        continue
                    elif leg_action == 'BUY' and high >= leg.target_price:
                        leg.exit_price = leg.target_price
                        leg.exit_time = ts
                        leg.exit_reason = 'leg_target'
                        continue
                
                # Check per-leg exit time
                if ts.time() >= leg_exit_time:
                    leg.exit_price = close
                    leg.exit_time = ts
                    leg.exit_reason = 'leg_time'
            
            # Check strategy-level SL/target
            combined_pnl = sum(l.get_pnl(day_trade.lot_size) for l in day_trade.legs)
            
            if strategy.strategy_stop_loss:
                if combined_pnl <= -strategy.strategy_stop_loss * day_trade.lot_size:
                    self._close_all_legs(day_trade, ts, 'stoploss')
                    return
            
            if strategy.strategy_target_profit:
                if combined_pnl >= strategy.strategy_target_profit * day_trade.lot_size:
                    self._close_all_legs(day_trade, ts, 'target')
                    return
            
            # Capture intraday PnL snapshot at each timestamp
            current_pnl = sum(
                leg.get_pnl(day_trade.lot_size) if not leg.is_closed 
                else (leg.entry_price - leg.exit_price if leg.leg_config.action == ActionType.SELL else leg.exit_price - leg.entry_price) * day_trade.lot_size * leg.leg_config.lots
                for leg in day_trade.legs
            )
            day_trade.intraday_pnl.append({
                'time': ts.strftime('%H:%M'),
                'pnl': round(current_pnl, 2)
            })
            
            # Check if all legs closed
            if all(l.is_closed for l in day_trade.legs):
                day_trade.exit_time = ts
                day_trade.exit_reason = 'all_legs_closed'
                return
        
        # Close remaining open legs at last timestamp
        last_ts = sorted_timestamps[-1]
        for leg in day_trade.legs:
            if not leg.is_closed:
                bar = leg.bars.get(last_ts)
                leg.exit_price = bar['close'] if bar else leg.current_price
                leg.exit_time = last_ts
                leg.exit_reason = 'time'
        
        day_trade.exit_time = last_ts
        day_trade.exit_reason = 'time'
    
    def _close_all_legs(self, day_trade: DayTrade, exit_time: datetime, reason: str):
        for leg in day_trade.legs:
            if not leg.is_closed:
                leg.exit_price = leg.current_price
                leg.exit_time = exit_time
                leg.exit_reason = reason
        day_trade.exit_time = exit_time
        day_trade.exit_reason = reason
    
    def _convert_to_trade_result(self, day_trade: DayTrade) -> TradeResult:
        leg_details = []
        for leg in day_trade.legs:
            leg_details.append({
                'ticker': leg.ticker,
                'strike': leg.strike,
                'option_type': leg.leg_config.option_type.value if hasattr(leg.leg_config.option_type, 'value') else leg.leg_config.option_type,
                'action': leg.leg_config.action.value if hasattr(leg.leg_config.action, 'value') else leg.leg_config.action,
                'lots': leg.leg_config.lots,
                'entry_price': leg.entry_price,
                'exit_price': leg.exit_price or leg.current_price,
                'entry_time': leg.entry_time.strftime('%H:%M:%S') if leg.entry_time else '',
                'exit_time': leg.exit_time.strftime('%H:%M:%S') if leg.exit_time else '',
                'sl_price': leg.sl_price,
                'target_price': leg.target_price,
                'entry_vwap': leg.entry_vwap,
                'exit_vwap': leg.current_vwap,
                'pnl_points': leg.get_pnl_points(),
                'pnl': leg.get_pnl(day_trade.lot_size),
                'exit_reason': leg.exit_reason or 'time'
            })
        
        return TradeResult(
            date=day_trade.trading_date,
            entry_time=day_trade.entry_time.strftime('%H:%M:%S'),
            exit_time=day_trade.exit_time.strftime('%H:%M:%S') if day_trade.exit_time else '',
            entry_premium=day_trade.total_entry_premium,
            exit_premium=day_trade.total_exit_premium,
            pnl=day_trade.total_pnl,
            pnl_points=day_trade.total_pnl_points,
            exit_reason=day_trade.exit_reason,
            leg_details=leg_details,
            intraday_pnl=day_trade.intraday_pnl
        )
    
    def _calculate_metrics(self, trades: List[TradeResult], lot_size: int) -> MetricsResult:
        if not trades:
            return MetricsResult(
                total_trades=0, winning_trades=0, losing_trades=0,
                win_rate=0, loss_rate=0, total_pnl=0, avg_profit=0,
                avg_loss=0, max_profit=0, max_loss=0, avg_daily_pnl=0,
                max_drawdown=0, max_drawdown_percent=0, max_drawdown_days=0,
                recovery_days=0, max_winning_streak=0, max_losing_streak=0
            )
        
        pnls = [t.pnl for t in trades]
        winning = [p for p in pnls if p > 0]
        losing = [p for p in pnls if p < 0]
        total_pnl = sum(pnls)
        
        # Drawdown
        cumulative = 0.0
        peak = 0.0
        max_dd = 0.0
        max_dd_start = None
        max_dd_end = None
        current_dd_start = None
        
        for i, pnl in enumerate(pnls):
            cumulative += pnl
            if cumulative > peak:
                peak = cumulative
                current_dd_start = i
            dd = peak - cumulative
            if dd > max_dd:
                max_dd = dd
                max_dd_start = current_dd_start
                max_dd_end = i
        
        # Streaks
        max_win = max_loss = 0
        cur_win = cur_loss = 0
        for pnl in pnls:
            if pnl > 0:
                cur_win += 1
                cur_loss = 0
                max_win = max(max_win, cur_win)
            elif pnl < 0:
                cur_loss += 1
                cur_win = 0
                max_loss = max(max_loss, cur_loss)
            else:
                cur_win = cur_loss = 0
        
        # Breakdowns
        day_wise = {}
        month_wise = {}
        for t in trades:
            wd = t.date.strftime('%A')
            day_wise[wd] = day_wise.get(wd, 0) + t.pnl
            mk = t.date.strftime('%Y-%m')
            month_wise[mk] = month_wise.get(mk, 0) + t.pnl
        
        # Margin calculation per Kotak Securities:
        # ₹1.15 lakhs per naked leg (short ATM option, 1 lot Nifty)
        # Straddle (2 legs) gets ~15% margin benefit due to combined position risk
        
        MARGIN_PER_LEG = 115000  # ₹1.15 lakhs per naked leg
        STRADDLE_BENEFIT = 0.85  # 15% benefit for straddle strategy
        
        # Count total legs and lots from first trade's leg details
        num_legs = len(trades[0].leg_details) if trades and trades[0].leg_details else 2
        total_lots = sum(leg.get('lots', 1) for leg in trades[0].leg_details) if trades and trades[0].leg_details else 1
        
        # Calculate margin: per leg × lots × benefit factor
        if num_legs >= 2:
            # Straddle/strangle - apply margin benefit
            estimated_margin = MARGIN_PER_LEG * total_lots * STRADDLE_BENEFIT
        else:
            # Single leg - full margin
            estimated_margin = MARGIN_PER_LEG * total_lots
        
        return MetricsResult(
            total_trades=len(trades),
            winning_trades=len(winning),
            losing_trades=len(losing),
            win_rate=len(winning) / len(trades) * 100,
            loss_rate=len(losing) / len(trades) * 100,
            total_pnl=total_pnl,
            avg_profit=sum(winning) / len(winning) if winning else 0,
            avg_loss=sum(losing) / len(losing) if losing else 0,
            max_profit=max(pnls),
            max_loss=min(pnls),
            avg_daily_pnl=total_pnl / len(trades),
            max_drawdown=max_dd,
            max_drawdown_percent=(max_dd / estimated_margin * 100) if estimated_margin > 0 else 0,
            max_drawdown_days=(max_dd_end - max_dd_start) if max_dd_start is not None and max_dd_end is not None else 0,
            recovery_days=0,
            max_winning_streak=max_win,
            max_losing_streak=max_loss,
            estimated_margin=estimated_margin,
            day_wise_pnl=day_wise,
            month_wise_pnl=month_wise
        )
    
    def _build_equity_curve(self, trades: List[TradeResult]) -> List[dict]:
        curve = []
        cumulative = 0.0
        for t in trades:
            cumulative += t.pnl
            curve.append({'date': t.date.isoformat(), 'pnl': t.pnl, 'cumulative_pnl': cumulative})
        return curve
