from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field


class CheckoutRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: UUID


class VerifyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    intent_id: UUID
    razorpay_payment_id: str = Field(pattern=r"^pay_[A-Za-z0-9]{1,80}$")
    razorpay_subscription_id: str = Field(pattern=r"^sub_[A-Za-z0-9]{1,80}$")
    razorpay_signature: str = Field(pattern=r"^[a-fA-F0-9]{64}$")


class IntentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    intent_id: UUID
