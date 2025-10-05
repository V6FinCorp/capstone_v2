from typing import Dict


class RiskManager:
    def __init__(self, cfg: Dict):
        self.portfolio_value = cfg.get("portfolio_value", 100000)
        self.position_risk_pct = cfg.get("position_risk_pct", 0.01)
        self.risk_reward = cfg.get("risk_reward", 2.0)
        self.max_drawdown_pct = cfg.get("max_drawdown_pct", 0.2)
        self.equity_peak = self.portfolio_value
        self.current_equity = self.portfolio_value

    def position_size(self, entry_price: float, stop_loss: float) -> int:
        """Calculate position size based on risk per trade"""
        risk_per_share = abs(entry_price - stop_loss)
        if risk_per_share == 0:
            return 0
        risk_amount = self.portfolio_value * self.position_risk_pct
        qty = int(risk_amount // risk_per_share)
        return max(qty, 0)

    def apply_trade_result(self, pnl: float):
        self.current_equity += pnl
        if self.current_equity > self.equity_peak:
            self.equity_peak = self.current_equity

    def drawdown_exceeded(self) -> bool:
        dd = (self.equity_peak - self.current_equity) / self.equity_peak
        return dd > self.max_drawdown_pct
