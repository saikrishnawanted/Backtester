import { useState, useEffect } from 'react'
import {
  LineChart, Line, BarChart, Bar, AreaChart, Area,
  XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer,
  ReferenceLine, Cell
} from 'recharts'
import './index.css'

// API Base URL
const API_URL = 'http://localhost:8000'

// Strategy Builder Component
function StrategyBuilder({ onRunBacktest, loading, loadedStrategy }) {
  const [strategy, setStrategy] = useState({
    name: 'My Strategy',
    index: 'NIFTY',
    expiry_type: 'WEEKLY',
    legs: [
      { option_type: 'CE', action: 'SELL', strike_type: 'ATM', lots: 1 },
      { option_type: 'PE', action: 'SELL', strike_type: 'ATM', lots: 1 }
    ],
    entry_time: '09:17',
    exit_time: '15:15',
    strategy_stop_loss: null,
    strategy_target_profit: null,
    use_spot_as_atm: true,
    lot_size: 75
  })

  const [fromDate, setFromDate] = useState('2025-12-01')
  const [toDate, setToDate] = useState('2025-12-31')
  const [saving, setSaving] = useState(false)
  const [saveMessage, setSaveMessage] = useState('')

  // Load strategy from templates
  useEffect(() => {
    if (loadedStrategy) {
      setStrategy({
        name: loadedStrategy.name || 'Loaded Strategy',
        index: loadedStrategy.index || 'NIFTY',
        expiry_type: loadedStrategy.expiry_type || 'WEEKLY',
        legs: loadedStrategy.legs || [],
        entry_time: loadedStrategy.entry_time?.substring(0, 5) || '09:17',
        exit_time: loadedStrategy.exit_time?.substring(0, 5) || '15:15',
        strategy_stop_loss: loadedStrategy.strategy_stop_loss,
        strategy_target_profit: loadedStrategy.strategy_target_profit,
        use_spot_as_atm: loadedStrategy.use_spot_as_atm ?? true,
        lot_size: loadedStrategy.lot_size || 75
      })
    }
  }, [loadedStrategy])

  const addLeg = () => {
    setStrategy(prev => ({
      ...prev,
      legs: [...prev.legs, { option_type: 'CE', action: 'SELL', strike_type: 'ATM', lots: 1 }]
    }))
  }

  const removeLeg = (index) => {
    setStrategy(prev => ({
      ...prev,
      legs: prev.legs.filter((_, i) => i !== index)
    }))
  }

  const updateLeg = (index, field, value) => {
    setStrategy(prev => ({
      ...prev,
      legs: prev.legs.map((leg, i) => i === index ? { ...leg, [field]: value } : leg)
    }))
  }

  const handleSubmit = () => {
    onRunBacktest({
      strategy: {
        ...strategy,
        entry_time: strategy.entry_time + ':00',
        exit_time: strategy.exit_time + ':00'
      },
      from_date: fromDate,
      to_date: toDate
    })
  }

  const saveStrategy = async () => {
    if (!strategy.name.trim()) {
      setSaveMessage('⚠️ Please enter a strategy name')
      return
    }
    setSaving(true)
    setSaveMessage('')
    try {
      const response = await fetch(`${API_URL}/api/strategies/save`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          ...strategy,
          entry_time: strategy.entry_time + ':00',
          exit_time: strategy.exit_time + ':00'
        })
      })
      const data = await response.json()
      if (data.success) {
        setSaveMessage(`✅ Saved as "${data.filename}"`)
      } else {
        setSaveMessage('❌ Failed to save strategy')
      }
    } catch (err) {
      setSaveMessage('❌ Error saving strategy')
      console.error(err)
    } finally {
      setSaving(false)
      setTimeout(() => setSaveMessage(''), 3000)
    }
  }


  return (
    <div className="card fade-in">
      <div className="section-header" style={{ marginBottom: '1rem' }}>
        <h2>📊 Strategy Builder</h2>
        <div className="flex items-center" style={{ gap: '1rem' }}>
          <span className="badge">{strategy.legs.length} Legs</span>
        </div>
      </div>

      {/* Strategy Name & Save */}
      <div className="flex items-center mb-lg" style={{ gap: '1rem' }}>
        <div className="form-group" style={{ margin: 0, flex: 1 }}>
          <label className="form-label">Strategy Name</label>
          <input
            type="text"
            className="form-control"
            value={strategy.name}
            onChange={e => setStrategy(prev => ({ ...prev, name: e.target.value }))}
            placeholder="Enter strategy name..."
          />
        </div>
        <button
          className="btn btn-secondary"
          onClick={saveStrategy}
          disabled={saving}
          style={{ marginTop: '1.5rem' }}
        >
          {saving ? '💾 Saving...' : '💾 Save as Template'}
        </button>
        {saveMessage && (
          <span style={{ marginTop: '1.5rem', fontSize: '0.9rem' }}>{saveMessage}</span>
        )}
      </div>

      {/* Basic Settings */}
      <div className="grid grid-4 mb-lg">
        <div className="form-group">
          <label className="form-label">Index</label>
          <select
            className="form-control form-select"
            value={strategy.index}
            onChange={e => setStrategy(prev => ({ ...prev, index: e.target.value }))}
          >
            <option value="NIFTY">Nifty</option>
            <option value="BANKNIFTY">BankNifty</option>
            <option value="FINNIFTY">FinNifty</option>
            <option value="MIDCPNIFTY">MidCap Nifty</option>
            <option value="SENSEX">Sensex</option>
            <option value="BANKEX">Bankex</option>
            <option value="USDINR">USD/INR</option>
          </select>
        </div>

        <div className="form-group">
          <label className="form-label">Expiry Type</label>
          <div className="toggle-group">
            <button
              className={`toggle-btn ${strategy.expiry_type === 'WEEKLY' ? 'active' : ''}`}
              onClick={() => setStrategy(prev => ({ ...prev, expiry_type: 'WEEKLY' }))}
            >
              Weekly
            </button>
            <button
              className={`toggle-btn ${strategy.expiry_type === 'MONTHLY' ? 'active' : ''}`}
              onClick={() => setStrategy(prev => ({ ...prev, expiry_type: 'MONTHLY' }))}
            >
              Monthly
            </button>
          </div>
        </div>

        <div className="form-group">
          <label className="form-label">Entry Time</label>
          <input
            type="time"
            className="form-control"
            value={strategy.entry_time}
            onChange={e => setStrategy(prev => ({ ...prev, entry_time: e.target.value }))}
          />
        </div>

        <div className="form-group">
          <label className="form-label">Exit Time</label>
          <input
            type="time"
            className="form-control"
            value={strategy.exit_time}
            onChange={e => setStrategy(prev => ({ ...prev, exit_time: e.target.value }))}
          />
        </div>
      </div>

      {/* Legs */}
      <div className="mb-lg">
        <div className="flex justify-between items-center mb-md">
          <h3>Position Legs</h3>
          <button className="btn btn-secondary" onClick={addLeg}>
            + Add Leg
          </button>
        </div>

        {strategy.legs.map((leg, index) => (
          <div key={index} className="leg-item fade-in">
            <div className="leg-number">L{index + 1}</div>

            <div className="form-group" style={{ margin: 0 }}>
              <label className="form-label">Lots</label>
              <input
                type="number"
                className="form-control"
                value={leg.lots}
                min={1}
                max={100}
                onChange={e => updateLeg(index, 'lots', parseInt(e.target.value) || 1)}
              />
            </div>

            <div className="form-group" style={{ margin: 0 }}>
              <label className="form-label">Action</label>
              <div className="toggle-group">
                <button
                  className={`toggle-btn ${leg.action === 'SELL' ? 'active' : ''}`}
                  onClick={() => updateLeg(index, 'action', 'SELL')}
                >
                  Sell
                </button>
                <button
                  className={`toggle-btn ${leg.action === 'BUY' ? 'active' : ''}`}
                  onClick={() => updateLeg(index, 'action', 'BUY')}
                >
                  Buy
                </button>
              </div>
            </div>

            <div className="form-group" style={{ margin: 0 }}>
              <label className="form-label">Strike</label>
              <select
                className="form-control form-select"
                value={leg.strike_type}
                onChange={e => updateLeg(index, 'strike_type', e.target.value)}
              >
                <option value="ITM5">ITM-5</option>
                <option value="ITM4">ITM-4</option>
                <option value="ITM3">ITM-3</option>
                <option value="ITM2">ITM-2</option>
                <option value="ITM1">ITM-1</option>
                <option value="ATM">ATM</option>
                <option value="OTM1">OTM+1</option>
                <option value="OTM2">OTM+2</option>
                <option value="OTM3">OTM+3</option>
                <option value="OTM4">OTM+4</option>
                <option value="OTM5">OTM+5</option>
              </select>
            </div>

            <div className="form-group" style={{ margin: 0 }}>
              <label className="form-label">Option</label>
              <div className="toggle-group">
                <button
                  className={`toggle-btn ${leg.option_type === 'CE' ? 'active' : ''}`}
                  onClick={() => updateLeg(index, 'option_type', 'CE')}
                  style={{ background: leg.option_type === 'CE' ? '#10b981' : '' }}
                >
                  Call
                </button>
                <button
                  className={`toggle-btn ${leg.option_type === 'PE' ? 'active' : ''}`}
                  onClick={() => updateLeg(index, 'option_type', 'PE')}
                  style={{ background: leg.option_type === 'PE' ? '#ef4444' : '' }}
                >
                  Put
                </button>
              </div>
            </div>

            <div className="form-group" style={{ margin: 0 }}>
              <label className="form-label">SL %</label>
              <input
                type="number"
                className="form-control"
                placeholder="25"
                style={{ width: '70px' }}
                value={leg.stop_loss_percent || ''}
                onChange={e => updateLeg(index, 'stop_loss_percent', e.target.value ? parseFloat(e.target.value) : null)}
              />
            </div>

            <div className="form-group" style={{ margin: 0 }}>
              <label className="form-label">Entry</label>
              <input
                type="time"
                className="form-control"
                style={{ width: '100px' }}
                value={leg.entry_time || ''}
                onChange={e => updateLeg(index, 'entry_time', e.target.value ? e.target.value + ':00' : null)}
              />
            </div>

            <div className="form-group" style={{ margin: 0 }}>
              <label className="form-label">Exit</label>
              <input
                type="time"
                className="form-control"
                style={{ width: '100px' }}
                value={leg.exit_time ? leg.exit_time.substring(0, 5) : ''}
                onChange={e => updateLeg(index, 'exit_time', e.target.value ? e.target.value + ':00' : null)}
              />
            </div>

            {strategy.legs.length > 1 && (
              <button className="remove-btn" onClick={() => removeLeg(index)}>
                ✕
              </button>
            )}
          </div>
        ))}
      </div>

      {/* Stop Loss & Target */}
      <div className="grid grid-4 mb-lg">
        <div className="form-group">
          <label className="form-label">Strategy Stop Loss (points)</label>
          <input
            type="number"
            className="form-control"
            placeholder="e.g., 5000"
            value={strategy.strategy_stop_loss || ''}
            onChange={e => setStrategy(prev => ({ ...prev, strategy_stop_loss: e.target.value ? parseFloat(e.target.value) : null }))}
          />
        </div>

        <div className="form-group">
          <label className="form-label">Strategy Target (points)</label>
          <input
            type="number"
            className="form-control"
            placeholder="e.g., 3000"
            value={strategy.strategy_target_profit || ''}
            onChange={e => setStrategy(prev => ({ ...prev, strategy_target_profit: e.target.value ? parseFloat(e.target.value) : null }))}
          />
        </div>

        <div className="form-group">
          <label className="form-label">Lot Size</label>
          <input
            type="number"
            className="form-control"
            value={strategy.lot_size}
            onChange={e => setStrategy(prev => ({ ...prev, lot_size: parseInt(e.target.value) || 25 }))}
          />
        </div>

        <div className="form-group">
          <label className="form-label">ATM Reference</label>
          <div className="toggle-group">
            <button
              className={`toggle-btn ${strategy.use_spot_as_atm ? 'active' : ''}`}
              onClick={() => setStrategy(prev => ({ ...prev, use_spot_as_atm: true }))}
            >
              Spot
            </button>
            <button
              className={`toggle-btn ${!strategy.use_spot_as_atm ? 'active' : ''}`}
              onClick={() => setStrategy(prev => ({ ...prev, use_spot_as_atm: false }))}
            >
              Futures
            </button>
          </div>
        </div>
      </div>

      {/* Date Range & Run */}
      <div className="date-range mb-lg">
        <span style={{ color: 'var(--text-secondary)' }}>From:</span>
        <input
          type="date"
          value={fromDate}
          onChange={e => setFromDate(e.target.value)}
        />
        <span style={{ color: 'var(--text-secondary)' }}>To:</span>
        <input
          type="date"
          value={toDate}
          onChange={e => setToDate(e.target.value)}
        />
        <div style={{ flex: 1 }}></div>
        <button
          className="btn btn-success btn-lg"
          onClick={handleSubmit}
          disabled={loading}
        >
          {loading ? '⏳ Running...' : '🚀 Start Backtest'}
        </button>
      </div>
    </div>
  )
}

// Metric Card Component
function MetricCard({ label, value, sublabel, type }) {
  const formatValue = (val) => {
    if (typeof val === 'number') {
      if (Math.abs(val) >= 1000) {
        return '₹' + val.toLocaleString('en-IN', { maximumFractionDigits: 0 })
      }
      return '₹' + val.toFixed(2)
    }
    return val
  }

  const isProfit = type === 'profit' || (typeof value === 'number' && value > 0)
  const isLoss = type === 'loss' || (typeof value === 'number' && value < 0)

  return (
    <div className={`metric-card ${isProfit ? 'profit' : ''} ${isLoss ? 'loss' : ''}`}>
      <div className="metric-label">{label}</div>
      <div className={`metric-value ${isProfit ? 'profit' : ''} ${isLoss ? 'loss' : ''}`}>
        {formatValue(value)}
      </div>
      {sublabel && <div className="metric-sublabel">{sublabel}</div>}
    </div>
  )
}

// CSV Export Function
function exportToCSV(trades, metrics) {
  const headers = ['Date', 'Day', 'Entry Time', 'Exit Time', 'Entry Premium', 'Exit Premium', 'PnL', 'PnL Points', 'Exit Reason']

  if (trades[0]?.leg_details) {
    trades[0].leg_details.forEach((leg, i) => {
      headers.push(`Leg${i + 1} Type`, `Leg${i + 1} Strike`, `Leg${i + 1} Entry`, `Leg${i + 1} Exit`, `Leg${i + 1} PnL`)
    })
  }

  const rows = trades.map(trade => {
    const tradeDate = new Date(trade.date)
    const dayNames = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday']
    const row = [
      trade.date, dayNames[tradeDate.getDay()], trade.entry_time, trade.exit_time,
      trade.entry_premium.toFixed(2), trade.exit_premium.toFixed(2),
      trade.pnl.toFixed(2), trade.pnl_points.toFixed(2), trade.exit_reason
    ]
    trade.leg_details?.forEach(leg => {
      row.push(`${leg.action} ${leg.option_type}`, leg.strike,
        leg.entry_price?.toFixed(2) || '', leg.exit_price?.toFixed(2) || '', leg.pnl?.toFixed(2) || '')
    })
    return row
  })

  rows.push([], ['SUMMARY'], ['Total Trades', metrics.total_trades],
    ['Total PnL', metrics.total_pnl.toFixed(2)], ['Win Rate', `${metrics.win_rate.toFixed(1)}%`])

  const csvContent = [headers.join(','), ...rows.map(row => row.join(','))].join('\n')
  const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' })
  const link = document.createElement('a')
  link.setAttribute('href', URL.createObjectURL(blob))
  link.setAttribute('download', `backtest_results_${new Date().toISOString().slice(0, 10)}.csv`)
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
}

// Intraday PnL Chart Component with Date Selector
function IntradayPnLChart({ trades }) {
  const [selectedDate, setSelectedDate] = useState(trades[0]?.date || '')

  // Get available dates from trades
  const availableDates = trades.map(t => t.date)

  // Get intraday data for selected date
  const selectedTrade = trades.find(t => t.date === selectedDate)
  const intradayData = selectedTrade?.intraday_pnl || []

  return (
    <div className="card mb-lg">
      <div className="flex justify-between items-center mb-md">
        <h3>📈 Intraday P&L</h3>
        <div className="flex items-center" style={{ gap: '0.5rem' }}>
          <label style={{ color: 'var(--text-secondary)', fontSize: '0.9rem' }}>Select Date:</label>
          <select
            className="form-control form-select"
            value={selectedDate}
            onChange={(e) => setSelectedDate(e.target.value)}
            style={{ width: 'auto', padding: '0.4rem 0.8rem' }}
          >
            {availableDates.map(date => (
              <option key={date} value={date}>{date}</option>
            ))}
          </select>
        </div>
      </div>

      {intradayData.length > 0 ? (
        <ResponsiveContainer width="100%" height={350}>
          <LineChart data={intradayData} margin={{ top: 20, right: 30, left: 20, bottom: 5 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" />
            <XAxis
              dataKey="time"
              tick={{ fill: '#6B7280', fontSize: 10 }}
              axisLine={{ stroke: 'rgba(255,255,255,0.1)' }}
              interval="preserveStartEnd"
            />
            <YAxis
              tick={{ fill: '#6B7280', fontSize: 11 }}
              tickFormatter={(value) => {
                if (Math.abs(value) >= 1000) {
                  return `₹${(value / 1000).toFixed(1)}k`
                }
                return `₹${value.toFixed(0)}`
              }}
              axisLine={{ stroke: 'rgba(255,255,255,0.1)' }}
              domain={['dataMin', 'dataMax']}
            />
            <Tooltip
              contentStyle={{
                background: 'rgba(17, 24, 39, 0.95)',
                border: '1px solid rgba(34, 197, 94, 0.3)',
                borderRadius: '8px',
                boxShadow: '0 4px 12px rgba(0,0,0,0.3)'
              }}
              labelStyle={{ color: '#F9FAFB', fontWeight: 'bold' }}
              formatter={(value) => [`₹${value.toLocaleString('en-IN')}`, 'P&L']}
            />
            <ReferenceLine y={0} stroke="rgba(255,255,255,0.3)" strokeDasharray="3 3" />
            <Line
              type="monotone"
              dataKey="pnl"
              stroke="#22c55e"
              strokeWidth={2}
              dot={false}
              activeDot={{ r: 4, fill: '#22c55e', stroke: '#fff', strokeWidth: 2 }}
            />
          </LineChart>
        </ResponsiveContainer>
      ) : (
        <div style={{ textAlign: 'center', padding: '2rem', color: 'var(--text-secondary)' }}>
          No intraday data available for this date
        </div>
      )}

      {selectedTrade && (
        <div style={{
          marginTop: '1rem',
          padding: '0.75rem 1rem',
          background: 'var(--bg-tertiary)',
          borderRadius: '8px',
          display: 'flex',
          justifyContent: 'space-between',
          fontSize: '0.9rem'
        }}>
          <span>Entry: <strong>{selectedTrade.entry_time}</strong></span>
          <span>Exit: <strong>{selectedTrade.exit_time}</strong></span>
          <span>Exit Reason: <strong style={{
            color: selectedTrade.exit_reason === 'stoploss' ? 'var(--color-loss)' :
              selectedTrade.exit_reason === 'target' ? 'var(--color-profit)' : 'inherit'
          }}>{selectedTrade.exit_reason}</strong></span>
          <span className={selectedTrade.pnl >= 0 ? 'profit' : 'loss'}>
            Day P&L: <strong>₹{selectedTrade.pnl.toLocaleString('en-IN', { maximumFractionDigits: 0 })}</strong>
          </span>
        </div>
      )}
    </div>
  )
}

// Results Dashboard Component
function ResultsDashboard({ results }) {
  if (!results || !results.success) {
    return null
  }

  const { metrics, trades, equity_curve } = results

  // Day-wise breakdown
  const dayOrder = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday']
  const dayWiseData = dayOrder.map(day => ({
    day,
    pnl: metrics.day_wise_pnl[day] || 0
  }))

  // Month-wise breakdown
  const monthWiseData = Object.entries(metrics.month_wise_pnl || {}).map(([month, pnl]) => ({
    month,
    pnl
  }))

  return (
    <div className="fade-in">
      {/* Intraday PnL Chart with Date Selector - Prominent at top */}
      <IntradayPnLChart trades={trades} />

      {/* Key Metrics */}
      <div className="section-header mt-lg">
        <h2>📈 Performance Summary</h2>
        <div className="flex items-center" style={{ gap: '1rem' }}>
          <span className="badge">{metrics.total_trades} Trades</span>
          <button
            className="btn btn-secondary"
            onClick={() => exportToCSV(trades, metrics)}
            style={{ padding: '0.5rem 1rem', fontSize: '0.85rem' }}
          >
            📥 Export CSV
          </button>
        </div>
      </div>

      <div className="grid grid-5 mb-lg">
        <MetricCard
          label="Overall Profit"
          value={metrics.total_pnl}
          sublabel={`${((metrics.total_pnl / metrics.estimated_margin) * 100).toFixed(1)}% ROI`}
          type={metrics.total_pnl >= 0 ? 'profit' : 'loss'}
        />
        <MetricCard
          label="Avg Daily P&L"
          value={metrics.avg_daily_pnl}
          type={metrics.avg_daily_pnl >= 0 ? 'profit' : 'loss'}
        />
        <MetricCard
          label="Max Profit"
          value={metrics.max_profit}
          type="profit"
        />
        <MetricCard
          label="Max Loss"
          value={metrics.max_loss}
          type="loss"
        />
        <MetricCard
          label="Est. Margin"
          value={metrics.estimated_margin}
        />
      </div>

      <div className="grid grid-5 mb-lg">
        <MetricCard
          label="Win Rate"
          value={`${metrics.win_rate.toFixed(0)}%`}
          sublabel={`${metrics.winning_trades} days`}
          type="profit"
        />
        <MetricCard
          label="Loss Rate"
          value={`${metrics.loss_rate.toFixed(0)}%`}
          sublabel={`${metrics.losing_trades} days`}
          type="loss"
        />
        <MetricCard
          label="Max Drawdown"
          value={metrics.max_drawdown}
          sublabel={`${metrics.max_drawdown_percent.toFixed(2)}%`}
          type="loss"
        />
        <MetricCard
          label="Win Streak"
          value={`${metrics.max_winning_streak} days`}
          type="profit"
        />
        <MetricCard
          label="Loss Streak"
          value={`${metrics.max_losing_streak} days`}
          type="loss"
        />
      </div>

      {/* Day-wise Breakdown */}
      <div className="card mb-lg">
        <h3 className="mb-md">📅 Day-wise Breakdown</h3>
        <table className="data-table">
          <thead>
            <tr>
              {dayOrder.map(day => (
                <th key={day}>{day.slice(0, 3)}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            <tr>
              {dayWiseData.map(({ day, pnl }) => (
                <td key={day} className={pnl >= 0 ? 'profit' : 'loss'}>
                  ₹{pnl.toLocaleString('en-IN', { maximumFractionDigits: 0 })}
                </td>
              ))}
            </tr>
          </tbody>
        </table>
      </div>

      {/* Detailed Data Table */}
      <div className="card">
        <h3 className="mb-md">📋 Detailed Trade Data</h3>
        <div style={{ overflowX: 'auto' }}>
          <table className="data-table" style={{ fontSize: '0.8rem', whiteSpace: 'nowrap' }}>
            <thead>
              <tr style={{ background: 'var(--bg-tertiary)' }}>
                <th>Date</th>
                <th>Day</th>
                <th>DTE</th>
                <th>Expiry</th>
                <th>Profit</th>
                <th>Lot Size</th>
                <th>Max P/L</th>
                <th>Entry</th>
                <th>Exit</th>
                <th>Exit Reason</th>
                {/* Dynamic columns for each leg */}
                {trades[0]?.leg_details?.map((leg, i) => (
                  <th key={i} style={{
                    background: leg.option_type === 'CE' ? 'rgba(16, 185, 129, 0.2)' : 'rgba(239, 68, 68, 0.2)'
                  }}>
                    {leg.action} {leg.lots}L {leg.option_type}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {trades.map((trade, i) => {
                // Calculate DTE (Days to Expiry) - Tuesday is expiry
                const tradeDate = new Date(trade.date)
                const dayOfWeek = tradeDate.getDay()
                const daysToTuesday = (2 - dayOfWeek + 7) % 7 || 7 // Tuesday = 2
                const dte = dayOfWeek === 2 ? 0 : daysToTuesday

                // Get expiry date (next Tuesday)
                const expiryDate = new Date(tradeDate)
                expiryDate.setDate(expiryDate.getDate() + dte)

                // Get day name
                const dayNames = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat']
                const dayName = dayNames[dayOfWeek]

                // Calculate max profit/loss from leg details
                const maxProfit = Math.max(...(trade.leg_details?.map(l => l.pnl) || [0]))
                const maxLoss = Math.min(...(trade.leg_details?.map(l => l.pnl) || [0]))

                return (
                  <tr key={i} style={{
                    background: i % 2 === 0 ? 'transparent' : 'rgba(255,255,255,0.02)'
                  }}>
                    <td>{trade.date}</td>
                    <td style={{
                      color: dayOfWeek === 2 ? 'var(--color-loss)' : 'inherit',
                      fontWeight: dayOfWeek === 2 ? 'bold' : 'normal'
                    }}>{dayName}</td>
                    <td style={{
                      color: dte === 0 ? 'var(--color-loss)' : 'var(--text-secondary)'
                    }}>{dte}</td>
                    <td>{expiryDate.toLocaleDateString('en-IN', { day: 'numeric', month: 'short' })}</td>
                    <td className={trade.pnl >= 0 ? 'profit' : 'loss'} style={{ fontWeight: 'bold' }}>
                      ₹{trade.pnl.toLocaleString('en-IN', { maximumFractionDigits: 0 })}
                    </td>
                    <td>{trade.leg_details?.[0]?.lots || 1}</td>
                    <td>
                      <span className="profit">+{maxProfit.toFixed(0)}</span>
                      {' / '}
                      <span className="loss">{maxLoss.toFixed(0)}</span>
                    </td>
                    <td>{trade.entry_time}</td>
                    <td>{trade.exit_time}</td>
                    <td style={{
                      color: trade.exit_reason === 'stoploss' || trade.exit_reason === 'leg_sl' ? 'var(--color-loss)' :
                        trade.exit_reason === 'target' || trade.exit_reason === 'leg_target' ? 'var(--color-profit)' :
                          'var(--text-secondary)',
                      fontSize: '0.75rem'
                    }}>{trade.exit_reason}</td>
                    {/* Per-leg P&L columns */}
                    {trade.leg_details?.map((leg, j) => (
                      <td key={j} style={{
                        background: leg.option_type === 'CE' ? 'rgba(16, 185, 129, 0.05)' : 'rgba(239, 68, 68, 0.05)',
                        textAlign: 'right',
                        borderLeft: leg.exit_reason === 'leg_sl' ? '3px solid var(--color-loss)' :
                          leg.exit_reason === 'leg_target' ? '3px solid var(--color-profit)' : 'none'
                      }}>
                        <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                          {leg.strike} @ {leg.entry_price?.toFixed(1)}→{leg.exit_price?.toFixed(1)}
                        </div>
                        <div className={leg.pnl >= 0 ? 'profit' : 'loss'} style={{ fontWeight: 'bold' }}>
                          ₹{leg.pnl?.toLocaleString('en-IN', { maximumFractionDigits: 0 })}
                        </div>
                        <div style={{
                          fontSize: '0.65rem',
                          color: leg.exit_reason === 'leg_sl' ? 'var(--color-loss)' :
                            leg.exit_reason === 'leg_target' ? 'var(--color-profit)' : 'var(--text-muted)',
                          fontWeight: leg.exit_reason === 'leg_sl' || leg.exit_reason === 'leg_target' ? 'bold' : 'normal'
                        }}>
                          {leg.exit_reason === 'leg_sl' ? '⛔ SL' : leg.exit_reason === 'leg_target' ? '🎯 TGT' : leg.exit_reason} @ {leg.exit_time}
                        </div>
                      </td>
                    ))}
                  </tr>
                )
              })}
            </tbody>
            {/* Summary row */}
            <tfoot>
              <tr style={{ background: 'var(--bg-tertiary)', fontWeight: 'bold' }}>
                <td colSpan={4}>TOTAL</td>
                <td className={metrics.total_pnl >= 0 ? 'profit' : 'loss'}>
                  ₹{metrics.total_pnl?.toLocaleString('en-IN', { maximumFractionDigits: 0 })}
                </td>
                <td colSpan={5}></td>
                {/* Sum per-leg P&L */}
                {trades[0]?.leg_details?.map((_, legIndex) => {
                  const legTotal = trades.reduce((sum, t) => sum + (t.leg_details?.[legIndex]?.pnl || 0), 0)
                  return (
                    <td key={legIndex} className={legTotal >= 0 ? 'profit' : 'loss'} style={{ textAlign: 'right' }}>
                      ₹{legTotal.toLocaleString('en-IN', { maximumFractionDigits: 0 })}
                    </td>
                  )
                })}
              </tr>
            </tfoot>
          </table>
        </div>
      </div>

      {/* Equity Curve - Line Chart */}
      <div className="card mt-lg">
        <h3 className="mb-md">📈 Equity Curve</h3>
        <ResponsiveContainer width="100%" height={250}>
          <AreaChart data={equity_curve} margin={{ top: 20, right: 30, left: 20, bottom: 5 }}>
            <defs>
              <linearGradient id="colorEquity" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor="#10B981" stopOpacity={0.3} />
                <stop offset="95%" stopColor="#10B981" stopOpacity={0} />
              </linearGradient>
            </defs>
            <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.1)" />
            <XAxis
              dataKey="date"
              tick={{ fill: '#9CA3AF', fontSize: 10 }}
              tickFormatter={(value) => value.slice(5)} // Show MM-DD
            />
            <YAxis
              tick={{ fill: '#9CA3AF', fontSize: 10 }}
              tickFormatter={(value) => `₹${(value / 1000).toFixed(0)}k`}
            />
            <Tooltip
              contentStyle={{ background: '#1F2937', border: '1px solid #374151', borderRadius: '8px' }}
              labelStyle={{ color: '#F9FAFB' }}
              formatter={(value) => [`₹${value.toLocaleString('en-IN')}`, 'Cumulative P&L']}
            />
            <ReferenceLine y={0} stroke="rgba(255,255,255,0.3)" strokeDasharray="3 3" />
            <Area
              type="monotone"
              dataKey="cumulative_pnl"
              stroke="#10B981"
              strokeWidth={2}
              fill="url(#colorEquity)"
            />
          </AreaChart>
        </ResponsiveContainer>
      </div>

      {/* Daily P&L Bar Chart */}
      <div className="card mt-lg">
        <h3 className="mb-md">📊 Daily P&L</h3>
        <ResponsiveContainer width="100%" height={300}>
          <BarChart data={equity_curve} margin={{ top: 20, right: 30, left: 20, bottom: 80 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.1)" />
            <XAxis
              dataKey="date"
              tick={{ fill: '#9CA3AF', fontSize: 9, angle: -45, textAnchor: 'end' }}
              interval={0}
              height={80}
              tickFormatter={(value) => value.slice(5)} // Show MM-DD
            />
            <YAxis
              tick={{ fill: '#9CA3AF', fontSize: 10 }}
              tickFormatter={(value) => `₹${(value / 1000).toFixed(0)}k`}
            />
            <Tooltip
              contentStyle={{ background: '#1F2937', border: '1px solid #374151', borderRadius: '8px' }}
              labelStyle={{ color: '#F9FAFB' }}
              formatter={(value) => [`₹${value.toLocaleString('en-IN')}`, 'Daily P&L']}
            />
            <ReferenceLine y={0} stroke="rgba(255,255,255,0.3)" />
            <Bar dataKey="pnl" radius={[4, 4, 0, 0]}>
              {equity_curve.map((entry, index) => (
                <Cell key={`cell-${index}`} fill={entry.pnl >= 0 ? '#10B981' : '#EF4444'} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>

      {/* Drawdown Chart */}
      <div className="card mt-lg">
        <h3 className="mb-md">📉 Drawdown</h3>
        <ResponsiveContainer width="100%" height={200}>
          <AreaChart
            data={(() => {
              let peak = 0
              return equity_curve.map(p => {
                if (p.cumulative_pnl > peak) peak = p.cumulative_pnl
                const dd = peak > 0 ? -((peak - p.cumulative_pnl) / peak * 100) : 0
                return { date: p.date, drawdown: dd }
              })
            })()}
            margin={{ top: 20, right: 30, left: 20, bottom: 5 }}
          >
            <defs>
              <linearGradient id="colorDrawdown" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor="#EF4444" stopOpacity={0.5} />
                <stop offset="95%" stopColor="#EF4444" stopOpacity={0.1} />
              </linearGradient>
            </defs>
            <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.1)" />
            <XAxis
              dataKey="date"
              tick={{ fill: '#9CA3AF', fontSize: 10 }}
              tickFormatter={(value) => value.slice(5)}
            />
            <YAxis
              tick={{ fill: '#9CA3AF', fontSize: 10 }}
              tickFormatter={(value) => `${value.toFixed(0)}%`}
              domain={['dataMin', 0]}
            />
            <Tooltip
              contentStyle={{ background: '#1F2937', border: '1px solid #374151', borderRadius: '8px' }}
              labelStyle={{ color: '#F9FAFB' }}
              formatter={(value) => [`${value.toFixed(1)}%`, 'Drawdown']}
            />
            <ReferenceLine y={0} stroke="rgba(255,255,255,0.3)" />
            <Area
              type="monotone"
              dataKey="drawdown"
              stroke="#EF4444"
              strokeWidth={2}
              fill="url(#colorDrawdown)"
            />
          </AreaChart>
        </ResponsiveContainer>
      </div>
    </div>
  )
}

// Templates Section Component
function TemplatesSection({ onLoadStrategy }) {
  const [templates, setTemplates] = useState([])
  const [savedStrategies, setSavedStrategies] = useState([])
  const [loading, setLoading] = useState(true)

  const fetchAll = async () => {
    setLoading(true)
    try {
      // Fetch pre-configured templates
      const templatesRes = await fetch(`${API_URL}/api/templates`)
      const templatesData = await templatesRes.json()
      setTemplates(templatesData.templates || [])

      // Fetch saved strategies
      const strategiesRes = await fetch(`${API_URL}/api/strategies`)
      const strategiesData = await strategiesRes.json()
      setSavedStrategies(strategiesData.strategies || [])
    } catch (err) {
      console.error('Failed to fetch:', err)
    } finally {
      setLoading(false)
    }
  }

  const loadSavedStrategy = async (filename) => {
    try {
      const response = await fetch(`${API_URL}/api/strategies/${filename}`)
      const strategy = await response.json()
      onLoadStrategy(strategy)
    } catch (err) {
      console.error('Failed to load strategy:', err)
    }
  }

  const deleteSavedStrategy = async (filename, e) => {
    e.stopPropagation()
    if (!confirm(`Delete strategy "${filename}"?`)) return
    try {
      await fetch(`${API_URL}/api/strategies/${filename}`, { method: 'DELETE' })
      fetchAll()
    } catch (err) {
      console.error('Failed to delete:', err)
    }
  }

  useEffect(() => {
    fetchAll()
  }, [])

  if (loading) {
    return (
      <div className="card">
        <h2 className="mb-lg">📚 Strategy Templates</h2>
        <div className="loading"><div className="spinner"></div></div>
      </div>
    )
  }

  return (
    <div>
      {/* Saved Strategies */}
      {savedStrategies.length > 0 && (
        <div className="card mb-lg">
          <h2 className="mb-lg">💾 My Saved Strategies</h2>
          <div className="grid grid-3">
            {savedStrategies.map((strat, index) => (
              <div
                key={index}
                className="card"
                style={{ cursor: 'pointer', position: 'relative' }}
                onClick={() => loadSavedStrategy(strat.filename)}
              >
                <h3>{strat.name}</h3>
                <p style={{ color: 'var(--text-secondary)', marginTop: '0.5rem' }}>
                  {strat.legs} legs
                </p>
                <button
                  className="btn btn-secondary"
                  style={{
                    position: 'absolute', top: '0.5rem', right: '0.5rem',
                    padding: '0.25rem 0.5rem', fontSize: '0.75rem'
                  }}
                  onClick={(e) => deleteSavedStrategy(strat.filename, e)}
                >
                  🗑️
                </button>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Pre-configured Templates */}
      <div className="card">
        <h2 className="mb-lg">📚 Strategy Templates</h2>
        <div className="grid grid-3">
          {templates.map((template, index) => (
            <div
              key={index}
              className="card"
              style={{ cursor: 'pointer' }}
              onClick={() => onLoadStrategy(template.strategy)}
            >
              <h3>{template.name}</h3>
              <p style={{ color: 'var(--text-secondary)', marginTop: '0.5rem' }}>
                {template.description}
              </p>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}

// Progress Bar Component
function ProgressBar({ progress, message }) {
  return (
    <div className="card mt-lg fade-in">
      <div className="flex justify-between mb-sm">
        <span>{message || 'Processing...'}</span>
        <span>{progress}%</span>
      </div>
      <div style={{
        width: '100%',
        background: 'var(--bg-tertiary)',
        borderRadius: '4px',
        height: '12px',
        overflow: 'hidden'
      }}>
        <div style={{
          width: `${progress}%`,
          background: 'var(--color-accent)',
          height: '100%',
          transition: 'width 0.3s ease'
        }}></div>
      </div>
    </div>
  )
}

// Main App Component
function App() {
  const [activeTab, setActiveTab] = useState('backtest')
  const [loading, setLoading] = useState(false)
  const [results, setResults] = useState(null)
  const [error, setError] = useState(null)
  const [loadedStrategy, setLoadedStrategy] = useState(null)

  // Progress State
  const [progress, setProgress] = useState(0)
  const [progressMessage, setProgressMessage] = useState('')

  useEffect(() => {
    // WebSocket connection for progress updates
    const ws = new WebSocket('ws://localhost:8000/ws')

    ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data)
        if (data.type === 'progress') {
          setProgress(data.current) // Assuming current is 0-100 percentage
          setProgressMessage(data.message)
        }
      } catch (e) {
        console.error('WS parse error', e)
      }
    }

    return () => {
      ws.close()
    }
  }, [])

  const runBacktest = async (request) => {
    setLoading(true)
    setError(null)
    setProgress(0)
    setProgressMessage('Starting backtest...')

    try {
      const response = await fetch(`${API_URL}/api/backtest`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(request)
      })

      const data = await response.json()

      if (data.success) {
        setResults(data)
        setActiveTab('results')
      } else {
        setError(data.message || 'Backtest failed')
      }
    } catch (err) {
      setError('Failed to connect to backend. Make sure the server is running on port 8000.')
      console.error(err)
    } finally {
      setLoading(false)
      setProgress(0)
    }
  }

  return (
    <div>
      {/* Header */}
      <header className="app-header">
        <div className="app-logo">
          <div className="app-logo-icon">📈</div>
          <span>Nifty Backtester</span>
        </div>

        <div className="nav-tabs">
          <button
            className={`nav-tab ${activeTab === 'backtest' ? 'active' : ''}`}
            onClick={() => setActiveTab('backtest')}
          >
            Strategy Builder
          </button>
          <button
            className={`nav-tab ${activeTab === 'results' ? 'active' : ''}`}
            onClick={() => setActiveTab('results')}
            disabled={!results}
          >
            Results
          </button>
          <button
            className={`nav-tab ${activeTab === 'templates' ? 'active' : ''}`}
            onClick={() => setActiveTab('templates')}
          >
            Templates
          </button>
        </div>

        <div style={{ width: '150px' }}></div>
      </header>

      {/* Main Content */}
      <main className="container">
        {error && (
          <div className="card mb-lg" style={{ borderColor: 'var(--color-loss)', background: 'var(--color-loss-bg)' }}>
            <p style={{ color: 'var(--color-loss)' }}>⚠️ {error}</p>
          </div>
        )}

        {loading && (
          <ProgressBar progress={progress} message={progressMessage} />
        )}

        {activeTab === 'backtest' && !loading && (
          <StrategyBuilder onRunBacktest={runBacktest} loading={loading} loadedStrategy={loadedStrategy} />
        )}

        {activeTab === 'results' && results && !loading && (
          <ResultsDashboard results={results} />
        )}

        {activeTab === 'templates' && !loading && (
          <TemplatesSection onLoadStrategy={(strategy) => {
            setLoadedStrategy(strategy)
            setActiveTab('backtest')
          }} />
        )}
      </main>
    </div>
  )
}

export default App
