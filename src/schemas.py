"""Pydantic schemas for the Placidusax Helpdesk Agent."""

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class Intent(str, Enum):
    """The five customer-request categories supported by Placidusax."""

    ORDER_STATUS = "ORDER_STATUS"
    CHECK_INVENTORY = "CHECK_INVENTORY"
    SIZE_ADVICE = "SIZE_ADVICE"
    RETURN_EXCHANGE = "RETURN_EXCHANGE"
    SHIPPING_PAYMENT = "SHIPPING_PAYMENT"


class IntentResult(BaseModel):
    """Structured result extracted from a customer's message."""

    intent: Intent = Field(
        description="The category of the customer's request."
    )

    order_id: Optional[str] = Field(
        default=None,
        description="The order code, if the customer provided one."
    )

    phone: Optional[str] = Field(
        default=None,
        description="The customer's phone number, if provided."
    )