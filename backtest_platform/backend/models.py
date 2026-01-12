"""
Pydantic models for the backtesting platform.
Defines request/response schemas for the API.
"""

from pydantic import BaseModel, Field
from typing import List, Optional, Literal
from datetime import date, time
from enum import Enum


class OptionType(str, Enum):
    CALL = "CE"
    PUT = "PE"


class ActionType(str, Enum):
    BUY = "BUY"
    SELL = "SELL"


class StrikeType(str, Enum):
    ATM = "ATM"
    OTM1 = "OTM1"
    OTM2 = "OTM2"
    OTM3 = "OTM3"
    OTM4 = "OTM4"
    OTM5 = "OTM5"
    ITM1 = "ITM1"
    ITM2 = "ITM2"
    ITM3 = "ITM3"
    ITM4 = "ITM4"
    ITM5 = "ITM5"


class ExpiryType(str, Enum):
    WEEKLY = "WEEKLY"
    MONTHLY = "MONTHLY"


class Leg(BaseModel):
    """A single leg of an options strategy."""
    option_type: OptionType = OptionType.CALL
    action: ActionType = ActionType.SELL
    strike_type: StrikeType = StrikeType.ATM
    lots: int = Field(default=1, ge=1, le=100)
    
    # Per-leg stop loss and target (optional) - in points
    stop_loss: Optional[float] = None
    target_profit: Optional[float] = None
    trailing_sl: Optional[float] = None
    
    # Per-leg stop loss/target as percentage of entry premium
    stop_loss_percent: Optional[float] = None  # e.g., 25 means exit if premium moves 25% against
    target_profit_percent: Optional[float] = None  # e.g., 50 means exit if premium decays 50%
    
    # Per-leg entry/exit times (override strategy-level timing)
    entry_time: Optional[str] = None  # Format: "HH:MM:SS" e.g., "09:22:00"
    exit_time: Optional[str] = None   # Format: "HH:MM:SS" e.g., "15:15:00"


class StrategyConfig(BaseModel):
    """Configuration for a backtest strategy."""
    name: str = "Unnamed Strategy"
    index: str = "NIFTY"
    expiry_type: ExpiryType = ExpiryType.WEEKLY
    
    # Legs of the strategy
    legs: List[Leg] = []
    
    # Entry/Exit timing
    entry_time: time = Field(default_factory=lambda: time(9, 22))
    exit_time: time = Field(default_factory=lambda: time(15, 15))
    
    # Strategy-level stop loss and target (points)
    strategy_stop_loss: Optional[float] = None
    strategy_target_profit: Optional[float] = None
    
    # Use spot as ATM reference (vs futures)
    use_spot_as_atm: bool = True
    
    # Lot size override (None = use default for index)
    lot_size: Optional[int] = None
    
    # VWAP-based entry/exit conditions
    use_vwap_entry: bool = False      # Only enter if premium < VWAP
    use_vwap_exit: bool = False       # Exit if price crosses above VWAP (for shorts)


class BacktestRequest(BaseModel):
    """Request to run a backtest."""
    strategy: StrategyConfig
    from_date: date
    to_date: date


class TradeResult(BaseModel):
    """Result of a single trade/day."""
    date: date
    entry_time: str
    exit_time: str
    entry_premium: float  # Combined entry premium
    exit_premium: float   # Combined exit premium
    pnl: float            # P&L in rupees
    pnl_points: float     # P&L in points
    exit_reason: str      # 'time', 'target', 'stoploss'
    
    # Per-leg details
    leg_details: List[dict] = []
    
    # Intraday PnL snapshots for minute-by-minute chart
    intraday_pnl: List[dict] = []


class MetricsResult(BaseModel):
    """Performance metrics for a backtest."""
    # Summary metrics
    total_trades: int
    winning_trades: int
    losing_trades: int
    win_rate: float
    loss_rate: float
    
    # P&L metrics
    total_pnl: float
    avg_profit: float
    avg_loss: float
    max_profit: float
    max_loss: float
    avg_daily_pnl: float
    
    # Drawdown
    max_drawdown: float
    max_drawdown_percent: float
    max_drawdown_days: int
    recovery_days: int
    
    # Streaks
    max_winning_streak: int
    max_losing_streak: int
    
    # Optional advanced metrics
    expectancy: Optional[float] = None
    profit_factor: Optional[float] = None
    sharpe_ratio: Optional[float] = None
    
    # Breakdowns
    day_wise_pnl: dict = {}      # {weekday: pnl}
    month_wise_pnl: dict = {}    # {year_month: pnl}
    
    # Estimated margin (approximate)
    estimated_margin: float = 0


class BacktestResponse(BaseModel):
    """Response from a backtest run."""
    success: bool
    message: str = ""
    
    # Dates processed
    from_date: Optional[date] = None
    to_date: Optional[date] = None
    
    # Results
    trades: List[TradeResult] = []
    metrics: Optional[MetricsResult] = None
    
    # Equity curve for charting
    equity_curve: List[dict] = []  # [{date, pnl, cumulative_pnl}]


class DateRangeResponse(BaseModel):
    """Available date range in the data."""
    min_date: date
    max_date: date
    trading_days: List[date]


class StrikesResponse(BaseModel):
    """Available strikes for a given date."""
    date: date
    spot_price: float
    atm_strike: int
    available_strikes: List[int]
    expiry_date: str
