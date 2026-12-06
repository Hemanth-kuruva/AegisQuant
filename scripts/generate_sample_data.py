"""Generate deterministic sample datasets in data/ for inspection & reproducibility."""

import json
from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.models.enums import MarketRegime
from src.services.client_generator import generate_synthetic_clients
from src.simulation.market_data import MarketDataGenerator


def main() -> None:
    data_dir = ROOT_DIR / "data"
    data_dir.mkdir(parents=True, exist_ok=True)

    clients = generate_synthetic_clients(count=50, seed=42)
    (data_dir / "sample_clients_50.json").write_text(
        json.dumps([c.model_dump() for c in clients], indent=2),
        encoding="utf-8",
    )

    gen = MarketDataGenerator(seed=42, horizon_months=24, regime=MarketRegime.MIXED)
    gen.prices_df.to_csv(data_dir / "sample_synthetic_market_prices.csv", index_label="month")
    gen.returns_df.to_csv(data_dir / "sample_synthetic_market_returns.csv", index_label="month")
    print(f"Generated sample client profiles and market datasets in {data_dir}")


if __name__ == "__main__":
    main()
