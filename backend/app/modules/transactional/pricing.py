"""What extra Email API emails cost. Priced and charged in US dollars: $1 buys 1,000 emails by default, and staff
can change the price per 1,000 in the admin area (stored in the platform settings table). Paystack charges USD by
card only: M-Pesa and Airtel Money take shillings."""

import math
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

SETTING_PRICE = "api_price_per_1000_usd"
CURRENCY = "USD"
DEFAULT_PRICE_PER_1000_USD = 1.0
MIN_PURCHASE_USD = 1
MAX_PURCHASE_USD = 5_000


@dataclass(frozen=True)
class Pricing:
    price_per_1000_usd: float
    min_usd: int = MIN_PURCHASE_USD
    max_usd: int = MAX_PURCHASE_USD

    def emails_for(self, amount_usd: float) -> int:
        """Whole emails an amount buys. Rounded down, so the customer never pays for a part email."""
        return math.floor(amount_usd * 1000 / self.price_per_1000_usd + 1e-9)


async def get_pricing(db: AsyncSession) -> Pricing:
    from app.modules.admin.models import Setting

    setting = await db.get(Setting, SETTING_PRICE)
    try:
        price = float(setting.value) if setting is not None else DEFAULT_PRICE_PER_1000_USD
    except (TypeError, ValueError):
        price = DEFAULT_PRICE_PER_1000_USD
    return Pricing(price if price > 0 else DEFAULT_PRICE_PER_1000_USD)
