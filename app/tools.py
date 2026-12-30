from pydantic import BaseModel,Field
class OrderLookup(BaseModel): order_id:str=Field(min_length=3,max_length=32)
class EligibilityInput(BaseModel): order_id:str; reason:str=Field(min_length=3,max_length=300)
class ProposeRefund(BaseModel): quote_id:str
# Deliberately no amount, percentage, approval flag, or idempotency key in any tool schema.
