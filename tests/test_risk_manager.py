import importlib
import pytest


rm_mod = importlib.import_module('src.risk.risk_manager')
RiskManager = getattr(rm_mod, 'RiskManager')


def test_position_size_zero_when_risk_zero():
    cfg = {'portfolio_value': 100000, 'position_risk_pct': 0.01}
    rm = RiskManager(cfg)
    # if stop == entry, position_size should be zero
    assert rm.position_size(100.0, 100.0) == 0


def test_position_size_positive_for_valid_stop():
    cfg = {'portfolio_value': 100000, 'position_risk_pct': 0.01}
    rm = RiskManager(cfg)
    qty = rm.position_size(100.0, 99.0)
    assert isinstance(qty, int)
    assert qty > 0


def test_drawdown_exceeded_logic():
    cfg = {'portfolio_value': 100000, 'position_risk_pct': 0.01, 'max_drawdown_pct': 0.1}
    rm = RiskManager(cfg)
    assert not rm.drawdown_exceeded()
    # apply a negative trade that reduces equity beyond max drawdown
    big_loss = -20000
    rm.apply_trade_result(big_loss)
    assert rm.drawdown_exceeded() is True
