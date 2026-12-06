"""Custom domain exceptions enforcing fail-closed safety invariants."""


class PortfolioSystemError(Exception):
    """Base exception for the Autonomous Portfolio Management System."""


class ClientNotFoundError(PortfolioSystemError):
    """Raised when a client ID does not exist."""


class InvalidClientProfileError(PortfolioSystemError):
    """Raised when a client profile fails validation or suitability checks."""


class ComplianceViolationError(PortfolioSystemError):
    """Raised when a proposed trade or allocation breaches compliance rules."""

    def __init__(self, reasons: list[str]):
        self.reasons = reasons
        super().__init__("; ".join(reasons))


class TradeExecutionError(PortfolioSystemError):
    """Raised when an approved trade cannot be executed safely."""


class DuplicateOrderError(TradeExecutionError):
    """Raised when an idempotency/order key has already been executed."""


class InsufficientFundsError(TradeExecutionError):
    """Raised when cash balance is insufficient for a buy order."""


class InsufficientHoldingsError(TradeExecutionError):
    """Raised when asset quantity is insufficient for a sell order."""


class OptimizationError(PortfolioSystemError):
    """Raised when mathematical portfolio optimization fails."""


class MarketDataError(PortfolioSystemError):
    """Raised when required market data is missing or invalid."""
