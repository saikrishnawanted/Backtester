"""
FastAPI backend server for the backtesting platform.
Provides REST API endpoints for running backtests and querying data.
"""

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from datetime import date, time
from pathlib import Path
import json
import logging
import os
import asyncio
from typing import List

from models import (
    StrategyConfig, BacktestRequest, BacktestResponse,
    DateRangeResponse, StrikesResponse, Leg, OptionType, ActionType, StrikeType
)
from data_loader import DataLoader, get_data_loader
from backtest_engine import BacktestEngine

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Nifty Options Backtesting Platform",
    description="High-performance backtesting for Nifty index options strategies",
    version="1.0.0"
)

# Enable CORS for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify your frontend URL
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize data loader with correct path
DATA_DIR = Path(__file__).parent.parent.parent  # Go up to Trading/Data
data_loader = DataLoader(str(DATA_DIR))
backtest_engine = BacktestEngine(data_loader)

# Saved strategies directory
STRATEGIES_DIR = Path(__file__).parent / "saved_strategies"
STRATEGIES_DIR.mkdir(exist_ok=True)


class ConnectionManager:
    """Manages WebSocket connections."""
    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        self.active_connections.remove(websocket)

    async def broadcast(self, message: dict):
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except Exception as e:
                logger.error(f"Error broadcasting message: {e}")
                # We might want to remove broken connections here, but disconnect handles it cleanly mostly


manager = ConnectionManager()


@app.get("/")
async def root():
    """Health check endpoint."""
    return {"status": "ok", "message": "Nifty Backtesting Platform API"}


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            # Keep connection alive, maybe wait for commands
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)


@app.get("/api/data/dates", response_model=DateRangeResponse)
async def get_available_dates(index: str = "Nifty"):
    """Get available trading dates for an index."""
    try:
        dates = data_loader.get_trading_dates(index)
        if not dates:
            raise HTTPException(status_code=404, detail=f"No data found for index: {index}")
        
        return DateRangeResponse(
            min_date=dates[0],
            max_date=dates[-1],
            trading_days=dates
        )
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Error getting dates: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/data/strikes")
async def get_available_strikes(
    index: str = "Nifty",
    trading_date: str = None  # YYYY-MM-DD format
):
    """Get available strikes for a trading date."""
    try:
        if trading_date:
            td = date.fromisoformat(trading_date)
        else:
            dates = data_loader.get_trading_dates(index)
            td = dates[-1] if dates else None
        
        if td is None:
            raise HTTPException(status_code=404, detail="No trading dates available")
        
        # Get spot price at 9:20 AM
        spot_price = data_loader.get_spot_at_time(index, td, time(9, 20))
        if spot_price is None:
            spot_price = data_loader.get_spot_at_time(index, td, time(9, 15))
        if spot_price is None:
            raise HTTPException(status_code=404, detail="No spot price found")
        
        atm_strike = data_loader.get_atm_strike(spot_price)
        
        # Get expiry
        expiry_code = data_loader.get_nearest_expiry(index, td)
        if not expiry_code:
            raise HTTPException(status_code=404, detail="No expiry found")
        
        strikes = data_loader.get_available_strikes(index, td, expiry_code)
        
        return StrikesResponse(
            date=td,
            spot_price=spot_price,
            atm_strike=atm_strike,
            available_strikes=strikes,
            expiry_date=expiry_code
        )
    except Exception as e:
        logger.error(f"Error getting strikes: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/backtest", response_model=BacktestResponse)
async def run_backtest(request: BacktestRequest):
    """Run a backtest with the given strategy configuration."""
    try:
        logger.info(f"Running backtest: {request.strategy.name}")
        logger.info(f"Date range: {request.from_date} to {request.to_date}")
        
        # Broadcast initial progress
        await manager.broadcast({
            "type": "progress",
            "current": 0,
            "total": 100,
            "message": "Loading data..."
        })
        
        # Load data for date range
        data_loader.load_for_date_range(request.strategy.index, request.from_date, request.to_date)
        
        # Get trading dates
        all_dates = data_loader.get_trading_dates(request.strategy.index)
        trading_dates = [d for d in all_dates if request.from_date <= d <= request.to_date]
        
        if not trading_dates:
            return BacktestResponse(
                success=False,
                message=f'No trading dates found between {request.from_date} and {request.to_date}'
            )
        
        logger.info(f'Running backtest for {len(trading_dates)} trading days')
        
        lot_size = request.strategy.lot_size or 75
        trades = []
        total_days = len(trading_dates)
        
        for i, trading_date in enumerate(trading_dates):
            # Broadcast progress with async yield to allow WebSocket send
            pct = int((i / total_days) * 95)
            await manager.broadcast({
                "type": "progress",
                "current": pct,
                "total": 100,
                "message": f"Simulating {trading_date} ({i+1}/{total_days})"
            })
            # Small yield to allow WebSocket messages to be sent
            await asyncio.sleep(0)
            
            try:
                day_trade = backtest_engine._simulate_day(request.strategy, trading_date, lot_size)
                if day_trade:
                    trades.append(backtest_engine._convert_to_trade_result(day_trade))
            except Exception as e:
                logger.error(f'Error simulating {trading_date}: {e}')
                continue
        
        # Calculating metrics
        await manager.broadcast({
            "type": "progress",
            "current": 95,
            "total": 100,
            "message": "Calculating metrics..."
        })
        await asyncio.sleep(0)
        
        if not trades:
            return BacktestResponse(success=False, message='No trades could be executed')
        
        trades.sort(key=lambda t: t.date)
        metrics = backtest_engine._calculate_metrics(trades, lot_size)
        equity_curve = backtest_engine._build_equity_curve(trades)
        
        # Final progress
        await manager.broadcast({
            "type": "progress",
            "current": 100,
            "total": 100,
            "message": "Backtest complete!"
        })
        
        return BacktestResponse(
            success=True,
            from_date=request.from_date,
            to_date=request.to_date,
            trades=trades,
            metrics=metrics,
            equity_curve=equity_curve
        )
        
    except Exception as e:
        logger.error(f"Backtest error: {e}", exc_info=True)
        return BacktestResponse(
            success=False,
            message=str(e)
        )


@app.post("/api/strategies/save")
async def save_strategy(strategy: StrategyConfig):
    """Save a strategy configuration."""
    try:
        filename = strategy.name.replace(" ", "_").lower() + ".json"
        filepath = STRATEGIES_DIR / filename
        
        with open(filepath, "w") as f:
            json.dump(strategy.model_dump(), f, indent=2, default=str)
        
        return {"success": True, "filename": filename}
        
    except Exception as e:
        logger.error(f"Error saving strategy: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/strategies")
async def list_strategies():
    """List all saved strategies."""
    try:
        strategies = []
        for filepath in STRATEGIES_DIR.glob("*.json"):
            with open(filepath) as f:
                strategy_data = json.load(f)
                strategies.append({
                    "filename": filepath.name,
                    "name": strategy_data.get("name", "Unknown"),
                    "legs": len(strategy_data.get("legs", []))
                })
        
        return {"strategies": strategies}
        
    except Exception as e:
        logger.error(f"Error listing strategies: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/strategies/{filename}")
async def get_strategy(filename: str):
    """Get a specific saved strategy."""
    try:
        filepath = STRATEGIES_DIR / filename
        if not filepath.exists():
            raise HTTPException(status_code=404, detail="Strategy not found")
        
        with open(filepath) as f:
            return json.load(f)
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error loading strategy: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.delete("/api/strategies/{filename}")
async def delete_strategy(filename: str):
    """Delete a saved strategy."""
    try:
        filepath = STRATEGIES_DIR / filename
        if not filepath.exists():
            raise HTTPException(status_code=404, detail="Strategy not found")
        
        os.remove(filepath)
        return {"success": True}
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting strategy: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# Pre-configured strategy templates
@app.get("/api/templates")
async def get_templates():
    """Get pre-configured strategy templates."""
    templates = [
        {
            "name": "ATM Short Straddle",
            "description": "Sell ATM CE and PE - Classic neutral strategy",
            "strategy": StrategyConfig(
                name="ATM Short Straddle",
                index="NIFTY",
                legs=[
                    Leg(option_type=OptionType.CALL, action=ActionType.SELL, strike_type=StrikeType.ATM, lots=1),
                    Leg(option_type=OptionType.PUT, action=ActionType.SELL, strike_type=StrikeType.ATM, lots=1)
                ],
                entry_time=time(9, 22),
                exit_time=time(15, 15)
            ).model_dump(mode='json')
        },
        {
            "name": "ATM Short Strangle",
            "description": "Sell OTM1 CE and PE - Wider profit range",
            "strategy": StrategyConfig(
                name="ATM Short Strangle",
                index="NIFTY",
                legs=[
                    Leg(option_type=OptionType.CALL, action=ActionType.SELL, strike_type=StrikeType.OTM1, lots=1),
                    Leg(option_type=OptionType.PUT, action=ActionType.SELL, strike_type=StrikeType.OTM1, lots=1)
                ],
                entry_time=time(9, 22),
                exit_time=time(15, 15)
            ).model_dump(mode='json')
        },
        {
            "name": "Iron Fly",
            "description": "Short straddle with OTM hedges",
            "strategy": StrategyConfig(
                name="Iron Fly",
                index="NIFTY",
                legs=[
                    Leg(option_type=OptionType.CALL, action=ActionType.SELL, strike_type=StrikeType.ATM, lots=1),
                    Leg(option_type=OptionType.PUT, action=ActionType.SELL, strike_type=StrikeType.ATM, lots=1),
                    Leg(option_type=OptionType.CALL, action=ActionType.BUY, strike_type=StrikeType.OTM3, lots=1),
                    Leg(option_type=OptionType.PUT, action=ActionType.BUY, strike_type=StrikeType.OTM3, lots=1)
                ],
                entry_time=time(9, 22),
                exit_time=time(15, 15)
            ).model_dump(mode='json')
        },
        {
            "name": "VWAP Short Straddle",
            "description": "Sell ATM straddle only when premium < VWAP, exit on VWAP cross or 20% SL",
            "strategy": StrategyConfig(
                name="VWAP Short Straddle",
                index="NIFTY",
                use_vwap_entry=True,
                use_vwap_exit=True,
                legs=[
                    Leg(option_type=OptionType.CALL, action=ActionType.SELL, strike_type=StrikeType.ATM, lots=1, stop_loss_percent=20),
                    Leg(option_type=OptionType.PUT, action=ActionType.SELL, strike_type=StrikeType.ATM, lots=1, stop_loss_percent=20)
                ],
                entry_time=time(9, 22),
                exit_time=time(15, 15)
            ).model_dump(mode='json')
        }
    ]
    
    return {"templates": templates}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=True)
