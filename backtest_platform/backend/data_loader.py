"""
High-performance data loader using pre-indexed bar lookup.
Inspired by PyAlgoMate's DataFrameFeed pattern for O(1) bar access.
"""

import pandas as pd
import numpy as np
from pathlib import Path
from functools import lru_cache
from datetime import datetime, date, time
from typing import Optional, List, Tuple, Dict
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Constants for Nifty
NIFTY_LOT_SIZE = 75  # New lot size as per SEBI Nov 2024 rules
NIFTY_STRIKE_INTERVAL = 50


class TickerParser:
    """Parse option tickers like NIFTY25D0224200CE."""
    
    # Pattern: NIFTY25D0224200CE
    PATTERN_PARTS = {
        'underlying': slice(0, -11),  # Everything except last 11 chars
    }
    
    # Month codes: Jan=1, Feb=2, ..., Oct=O, Nov=N, Dec=D
    MONTH_CODES = {
        '1': 1, '2': 2, '3': 3, '4': 4, '5': 5, '6': 6,
        '7': 7, '8': 8, '9': 9, 'O': 10, 'N': 11, 'D': 12
    }
    
    MONTH_TO_CODE = {
        1: '1', 2: '2', 3: '3', 4: '4', 5: '5', 6: '6',
        7: '7', 8: '8', 9: '9', 10: 'O', 11: 'N', 12: 'D'
    }
    
    @classmethod
    def parse_fast(cls, ticker: str) -> Optional[Dict]:
        """Fast ticker parsing without regex."""
        if ticker in ['NIFTY', 'BANKNIFTY', 'FINNIFTY', 'MIDCPNIFTY', 'SENSEX', 'BANKEX', 'USDINR']:
            return {'is_spot': True, 'underlying': ticker}
        
        # Find where the year starts (2 digits before month code)
        # NIFTY25D0224200CE - format: UNDERLYING + YY + M + DD + STRIKE + CE/PE
        if len(ticker) < 10:
            return None
            
        opt_type = ticker[-2:]
        if opt_type not in ('CE', 'PE'):
            return None
        
        # Work backwards: last 2 = CE/PE, then strike digits, then DD, then M, then YY
        try:
            # Find the position where strike starts (after YYMD)
            # This is tricky, so let's use a simpler approach
            import re
            match = re.match(r'^([A-Z]+)(\d{2})([A-Z\d])(\d{2})(\d+)(CE|PE)$', ticker)
            if not match:
                return None
            
            underlying, year, month_code, day, strike, opt_type = match.groups()
            month = cls.MONTH_CODES.get(month_code)
            if month is None:
                return None
            
            return {
                'is_spot': False,
                'underlying': underlying,
                'year': 2000 + int(year),
                'month': month,
                'day': int(day),
                'strike': int(strike),
                'option_type': opt_type,
                'expiry_code': f'{month_code}{day}'
            }
        except:
            return None
    
    @classmethod
    def build_ticker(cls, underlying: str, expiry_date: date, strike: int, option_type: str) -> str:
        """Build a ticker string from components."""
        year = expiry_date.year % 100
        month_code = cls.MONTH_TO_CODE[expiry_date.month]
        day = f'{expiry_date.day:02d}'
        return f'{underlying}{year}{month_code}{day}{strike}{option_type}'


class OptimizedDataLoader:
    """
    High-performance data loader with pre-indexed bar lookup.
    
    Key optimizations:
    1. Pre-indexes all bars by (date, ticker, time) for O(1) lookup
    2. Uses itertuples() for fast DataFrame iteration
    3. Caches resampled minute data
    """
    
    # Month folder name mapping
    MONTH_FOLDERS = {
        1: 'Jan', 2: 'Feb', 3: 'Mar', 4: 'Apr', 5: 'May', 6: 'Jun',
        7: 'Jul', 8: 'Aug', 9: 'Sep', 10: 'Oct', 11: 'Nov', 12: 'Dec'
    }
    
    def __init__(self, data_dir: str):
        self.data_dir = Path(data_dir)
        
        # Per-month cache: (index, month_key) -> DataFrame
        self._month_cache: Dict[Tuple[str, str], pd.DataFrame] = {}
        
        # Loaded months tracker: set of (index, month_key)
        self._loaded_months: set = set()
        
        # Combined index cache (after loading specific months)
        self._df_cache: Dict[str, pd.DataFrame] = {}
        
        # Pre-indexed data structures for O(1) lookup
        self._day_ticker_cache: Dict[str, Dict[Tuple[date, str], pd.DataFrame]] = {}
        self._minute_cache: Dict[str, Dict[Tuple[date, str], pd.DataFrame]] = {}
        
        # Trading dates cache
        self._trading_dates: Dict[str, List[date]] = {}
        
        # Expiry cache
        self._expiry_cache: Dict[str, Dict[date, List[str]]] = {}
        
        # Discover available months
        self._available_months: Dict[str, List[str]] = {}
        self._discover_available_months()
    
    def _discover_available_months(self):
        """Scan for available month folders."""
        data_subdir = self.data_dir / 'Data'
        if data_subdir.exists():
            for month_dir in data_subdir.iterdir():
                if month_dir.is_dir():
                    # Check what indexes are available in this month
                    for pq in month_dir.glob('*.parquet'):
                        index_name = pq.stem.lower()
                        if index_name not in self._available_months:
                            self._available_months[index_name] = []
                        self._available_months[index_name].append(month_dir.name)
        
        logger.info(f'Discovered months: {self._available_months}')
    
    def _get_month_folder(self, month_num: int) -> str:
        """Get month folder name from month number."""
        return self.MONTH_FOLDERS.get(month_num, f'{month_num:02d}')
    
    def _get_months_for_range(self, from_date: date, to_date: date) -> List[str]:
        """Get list of month folder names needed for a date range."""
        months = set()
        current = from_date.replace(day=1)
        while current <= to_date:
            months.add(self._get_month_folder(current.month))
            # Move to next month
            if current.month == 12:
                current = current.replace(year=current.year + 1, month=1)
            else:
                current = current.replace(month=current.month + 1)
        return list(months)
    
    def _load_month(self, index: str, month_folder: str) -> Optional[pd.DataFrame]:
        """Load a specific month's parquet file."""
        cache_key = (index.lower(), month_folder)
        if cache_key in self._month_cache:
            return self._month_cache[cache_key]
        
        # Try to find the parquet file
        index_variants = [index, index.lower(), index.upper(), index.title()]
        if index.lower() == 'nifty':
            index_variants.extend(['Nifty', 'NIFTY'])
        
        data_subdir = self.data_dir / 'Data' / month_folder
        if not data_subdir.exists():
            return None
        
        for variant in index_variants:
            p = data_subdir / f'{variant}.parquet'
            if p.exists():
                logger.info(f'Loading {month_folder}/{variant}.parquet...')
                df = pd.read_parquet(p)
                df['Date/Time'] = pd.to_datetime(df['Date/Time'])
                df['_date'] = df['Date/Time'].dt.date
                self._month_cache[cache_key] = df
                return df
        
        return None
    
    def load_for_date_range(self, index: str, from_date: date, to_date: date):
        """Lazy load only the months needed for the requested date range."""
        months_needed = self._get_months_for_range(from_date, to_date)
        logger.info(f'Date range {from_date} to {to_date} needs months: {months_needed}')
        
        # Load each needed month
        dfs = []
        for month in months_needed:
            df = self._load_month(index, month)
            if df is not None:
                dfs.append(df)
        
        if not dfs:
            # Fallback: try root directory parquet
            for variant in [index, index.lower(), index.upper(), index.title(), 'Nifty']:
                p = self.data_dir / f'{variant}.parquet'
                if p.exists():
                    logger.info(f'Fallback: Loading {p.name}...')
                    df = pd.read_parquet(p)
                    df['Date/Time'] = pd.to_datetime(df['Date/Time'])
                    df['_date'] = df['Date/Time'].dt.date
                    dfs.append(df)
                    break
        
        if not dfs:
            logger.warning(f'No data found for {index} in months {months_needed}')
            return
        
        # Combine and filter to date range
        df = pd.concat(dfs, ignore_index=True)
        df = df[(df['_date'] >= from_date) & (df['_date'] <= to_date)]
        df = df.sort_values(['Ticker', 'Date/Time']).drop_duplicates(
            subset=['Ticker', 'Date/Time'], keep='first'
        )
        
        self._df_cache[index] = df
        self._trading_dates[index] = sorted(df['_date'].unique().tolist())
        self._day_ticker_cache[index] = {}
        self._minute_cache[index] = {}
        self._expiry_cache[index] = {}
        
        logger.info(f'Loaded {len(df):,} rows, {len(self._trading_dates[index])} trading days for {index}')
    
    def _ensure_loaded(self, index: str):
        """Ensure index data is loaded (for backwards compatibility)."""
        if index not in self._df_cache:
            # Load all available months as fallback
            logger.info(f'Loading all available data for {index}...')
            available = self._available_months.get(index.lower(), [])
            if available:
                dfs = []
                for month in available:
                    df = self._load_month(index, month)
                    if df is not None:
                        dfs.append(df)
                if dfs:
                    df = pd.concat(dfs, ignore_index=True)
                    df = df.sort_values(['Ticker', 'Date/Time']).drop_duplicates(
                        subset=['Ticker', 'Date/Time'], keep='first'
                    )
                    self._df_cache[index] = df
                    self._trading_dates[index] = sorted(df['_date'].unique().tolist())
                    self._day_ticker_cache[index] = {}
                    self._minute_cache[index] = {}
                    self._expiry_cache[index] = {}
                    logger.info(f'Loaded {len(df):,} rows for {index}')
    
    def _get_day_data(self, index: str, trading_date: date, ticker: str) -> pd.DataFrame:
        """Get data for a specific day and ticker with caching."""
        self._ensure_loaded(index)
        
        cache_key = (trading_date, ticker)
        cache = self._day_ticker_cache[index]
        
        if cache_key not in cache:
            df = self._df_cache[index]
            mask = (df['_date'] == trading_date) & (df['Ticker'] == ticker)
            cache[cache_key] = df[mask].copy()
        
        return cache[cache_key]
    
    def _get_minute_data(self, index: str, trading_date: date, ticker: str) -> pd.DataFrame:
        """Get minute-resampled data for a day/ticker with caching."""
        cache_key = (trading_date, ticker)
        cache = self._minute_cache.get(index, {})
        
        if cache_key not in cache:
            day_data = self._get_day_data(index, trading_date, ticker)
            
            if len(day_data) == 0:
                return pd.DataFrame()
            
            # Resample to 1-minute
            resampled = day_data.set_index('Date/Time').resample('1min').agg({
                'Open': 'first',
                'High': 'max',
                'Low': 'min',
                'Close': 'last',
                'Volume': 'sum',
                'Open Interest': 'last'
            }).dropna().reset_index()
            
            cache[cache_key] = resampled
            self._minute_cache[index] = cache
        
        return cache[cache_key]
    
    def get_trading_dates(self, index: str = 'Nifty') -> List[date]:
        """Get all available trading dates for an index."""
        self._ensure_loaded(index)
        return self._trading_dates.get(index, [])
    
    def get_date_range(self, index: str = 'Nifty') -> Tuple[date, date]:
        """Get min and max dates for an index."""
        dates = self.get_trading_dates(index)
        return (dates[0], dates[-1])
    
    def get_spot_at_time(self, index: str, trading_date: date, t: time) -> Optional[float]:
        """Get spot price at a specific time on a trading day."""
        spot_ticker = index.upper()
        day_data = self._get_day_data(index, trading_date, spot_ticker)
        
        if len(day_data) == 0:
            return None
        
        dt = datetime.combine(trading_date, t)
        mask = day_data['Date/Time'] <= dt
        valid = day_data[mask]
        
        if len(valid) == 0:
            return day_data.iloc[0]['Close']
        
        return valid.iloc[-1]['Close']
    
    def get_available_expiries(self, index: str, trading_date: date) -> List[str]:
        """Get available expiry codes for a trading date."""
        self._ensure_loaded(index)
        
        if trading_date in self._expiry_cache[index]:
            return self._expiry_cache[index][trading_date]
        
        df = self._df_cache[index]
        day_df = df[df['_date'] == trading_date]
        tickers = day_df['Ticker'].unique()
        
        expiries = set()
        for ticker in tickers:
            parsed = TickerParser.parse_fast(ticker)
            if parsed and not parsed.get('is_spot'):
                expiries.add(parsed['expiry_code'])
        
        result = sorted(list(expiries))
        self._expiry_cache[index][trading_date] = result
        return result
    
    def get_nearest_expiry(self, index: str, trading_date: date) -> Optional[str]:
        """Get the nearest (weekly) expiry code for a trading date."""
        expiries = self.get_available_expiries(index, trading_date)
        if not expiries:
            return None
        
        td_month = trading_date.month
        td_day = trading_date.day
        current_month_code = TickerParser.MONTH_TO_CODE[td_month]
        
        valid_expiries = []
        for exp in expiries:
            month_code = exp[0]
            day = int(exp[1:])
            if month_code == current_month_code and day >= td_day:
                valid_expiries.append((day, exp))
        
        if valid_expiries:
            valid_expiries.sort()
            return valid_expiries[0][1]
        
        return expiries[0] if expiries else None
    
    def get_atm_strike(self, spot_price: float, strike_interval: int = NIFTY_STRIKE_INTERVAL) -> int:
        """Calculate ATM strike from spot price."""
        return round(spot_price / strike_interval) * strike_interval
    
    def get_strike_for_type(
        self, 
        atm_strike: int, 
        strike_type: str, 
        option_type: str,
        strike_interval: int = NIFTY_STRIKE_INTERVAL
    ) -> int:
        """Get strike price based on strike type."""
        if strike_type == 'ATM':
            return atm_strike
        
        is_otm = strike_type.startswith('OTM')
        offset = int(strike_type[3:]) if len(strike_type) > 3 else int(strike_type[-1])
        
        if is_otm:
            if option_type == 'CE':
                return atm_strike + (offset * strike_interval)
            else:
                return atm_strike - (offset * strike_interval)
        else:  # ITM
            if option_type == 'CE':
                return atm_strike - (offset * strike_interval)
            else:
                return atm_strike + (offset * strike_interval)
    
    def get_option_minute_bars(
        self,
        index: str,
        trading_date: date,
        expiry_code: str,
        strike: int,
        option_type: str,
        start_time: Optional[time] = None,
        end_time: Optional[time] = None
    ) -> pd.DataFrame:
        """Get minute-level OHLCV data for an option contract."""
        # Build ticker
        month_code = expiry_code[0]
        day = int(expiry_code[1:])
        
        month = TickerParser.MONTH_CODES.get(month_code, trading_date.month)
        year = trading_date.year
        if trading_date.month == 12 and month == 1:
            year += 1
        
        expiry_date = date(year, month, day)
        ticker = TickerParser.build_ticker(index.upper(), expiry_date, strike, option_type)
        
        # Get minute data
        data = self._get_minute_data(index, trading_date, ticker)
        
        if len(data) == 0:
            return data
        
        # Filter by time
        if start_time:
            start_dt = datetime.combine(trading_date, start_time)
            data = data[data['Date/Time'] >= start_dt]
        
        if end_time:
            end_dt = datetime.combine(trading_date, end_time)
            data = data[data['Date/Time'] <= end_dt]
        
        return data.reset_index(drop=True)
    
    def get_option_bars_indexed(
        self,
        index: str,
        trading_date: date,
        expiry_code: str,
        strike: int,
        option_type: str,
        start_time: Optional[time] = None,
        end_time: Optional[time] = None,
        include_vwap: bool = False
    ) -> Dict[datetime, dict]:
        """
        Get minute-level bars as a pre-indexed dict for O(1) lookup.
        Returns: {datetime: {'open': x, 'high': x, 'low': x, 'close': x, 'vwap': x}}
        
        If include_vwap is True, calculates cumulative VWAP from market open.
        """
        data = self.get_option_minute_bars(
            index, trading_date, expiry_code, strike, option_type,
            start_time, end_time
        )
        
        if len(data) == 0:
            return {}
        
        # Calculate VWAP if requested
        if include_vwap and 'Volume' in data.columns:
            # Typical price = (High + Low + Close) / 3
            data = data.copy()
            data['TypicalPrice'] = (data['High'] + data['Low'] + data['Close']) / 3
            data['PriceVolume'] = data['TypicalPrice'] * data['Volume']
            # Cumulative sums for running VWAP
            data['CumPV'] = data['PriceVolume'].cumsum()
            data['CumVol'] = data['Volume'].cumsum()
            # VWAP = cumulative(price*volume) / cumulative(volume)
            data['VWAP'] = data['CumPV'] / data['CumVol'].replace(0, np.nan)
            data['VWAP'] = data['VWAP'].ffill()  # Forward fill NaN values
        
        # Build indexed dict using itertuples (fast!)
        result = {}
        for row in data.itertuples():
            bar = {
                'open': row.Open,
                'high': row.High,
                'low': row.Low,
                'close': row.Close,
                'volume': row.Volume,
                'oi': getattr(row, '_7', 0)  # Open Interest
            }
            if include_vwap and hasattr(row, 'VWAP'):
                bar['vwap'] = row.VWAP if not pd.isna(row.VWAP) else row.Close
            result[row._1] = bar  # _1 is Date/Time after reset_index
        
        return result
    
    def get_vwap_at_time(
        self,
        index: str,
        trading_date: date,
        ticker: str,
        target_time: time
    ) -> Optional[float]:
        """
        Calculate VWAP from market open to target_time for a ticker.
        Uses typical price: (High + Low + Close) / 3
        """
        day_data = self._get_day_data(index, trading_date, ticker)
        if len(day_data) == 0:
            return None
        
        target_dt = datetime.combine(trading_date, target_time)
        data = day_data[day_data['Date/Time'] <= target_dt]
        
        if len(data) == 0:
            return None
        
        # Calculate VWAP
        typical_price = (data['High'] + data['Low'] + data['Close']) / 3
        volume = data['Volume']
        
        total_volume = volume.sum()
        if total_volume == 0:
            return data.iloc[-1]['Close']  # Fallback to last close
        
        vwap = (typical_price * volume).sum() / total_volume
        return float(vwap)
    
    # Keep compatibility with old interface
    def get_option_data(self, *args, **kwargs):
        """Compatibility wrapper."""
        return self.get_option_minute_bars(*args, **kwargs)
    
    def get_option_data_resampled(self, *args, **kwargs):
        """Compatibility wrapper."""
        return self.get_option_minute_bars(*args, **kwargs)


# Alias for compatibility
DataLoader = OptimizedDataLoader


# Singleton instance for get_data_loader
_data_loader: Optional[OptimizedDataLoader] = None


def get_data_loader(data_dir: str = None) -> OptimizedDataLoader:
    """Get or create the singleton data loader."""
    global _data_loader
    if _data_loader is None:
        if data_dir is None:
            data_dir = str(Path(__file__).parent.parent.parent)
        _data_loader = OptimizedDataLoader(data_dir)
    return _data_loader
