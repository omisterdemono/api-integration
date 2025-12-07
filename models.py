from pydantic import BaseModel
from typing import Optional

class WeatherResponse(BaseModel):
    city: str
    temperature: float
    description: str
    source: str

class WebhookPayload(BaseModel):
    event: str
    data: dict
    timestamp: str

class WebhookResponse(BaseModel):
    status: str
    message: str
