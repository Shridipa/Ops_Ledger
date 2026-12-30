from pydantic import BaseModel,Field
class OrderLookup(BaseModel):
    order_id:str=Field(min_length=8,max_length=32,pattern=r"^ORD-\\d+$")
class EligibilityInput(BaseModel):
    order_id:str=Field(min_length=8,max_length=32,pattern=r"^ORD-\\d+$")
    reason:str=Field(min_length=3,max_length=300)
class ProposeRefund(BaseModel):
    quote_id:str=Field(min_length=8,max_length=64)
class PolicySearch(BaseModel):
    query:str=Field(min_length=2,max_length=300)
class EscalationInput(BaseModel):
    reason:str=Field(min_length=3,max_length=250)
    order_id:str|None=None
# Intentionally no schema accepts a refund amount, percentage, approval flag or idempotency key.
