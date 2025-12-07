from datetime import datetime
import json
from typing import Optional
from fastapi.responses import JSONResponse
import hmac
import hashlib
from config import settings
from services.cache import cache
from models import WeatherResponse, WebhookPayload, WebhookResponse
import logger_config
from logger_config import logger
from prometheus_client import Counter, Histogram, make_asgi_app
from starlette.middleware.base import BaseHTTPMiddleware
import time
from fastapi import Body, FastAPI, HTTPException, Header, Request, Depends
from services.external_api import weather_service, exchange_service
from models import WeatherResponse, WebhookPayload, WebhookResponse
from database import engine, get_session, init_db
from models_db import ExchangeRate, Weather, WebhookEvent
from sqlalchemy.ext.asyncio import AsyncSession


REQUEST_COUNT = Counter("http_requests_total", "Total HTTP requests", ["method","endpoint","http_status"])
REQUEST_LATENCY = Histogram("http_request_latency_seconds", "Latency for HTTP requests", ["endpoint"])


class MetricsMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        start = time.time()
        endpoint = request.url.path
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
        except Exception as e:
            raise
        finally:
            resp_time = time.time() - start
            REQUEST_COUNT.labels(method=request.method, endpoint=endpoint, http_status=str(status)).inc()
            REQUEST_LATENCY.labels(endpoint=endpoint).observe(resp_time)
        return response
    
app = FastAPI(title="API Integration Service")

app.add_middleware(MetricsMiddleware)

# mount prometheus /metrics
metrics_app = make_asgi_app()
app.mount("/metrics", metrics_app)


@app.on_event("startup")
async def startup_event():
    await init_db()
    await cache.connect()
    logger.info("Database tables created/checked")

@app.on_event("shutdown")
async def shutdown_event():
    await cache.disconnect()
    await engine.dispose()


@app.get("/weather/{city}", response_model=WeatherResponse)
async def get_weather(city: str, db: AsyncSession = Depends(get_session)):
    """
    Отримати погоду для міста з кешуванням
    """
    data = await weather_service.get_weather(city)

    if "error" in data:
        logger.info(f"Error in data: {data}")
        raise HTTPException(status_code=400, detail=data["error"])
    
    # Save in DB
    if data.get("source") == "api":
        weather_record = Weather(
            city=data.get("name", city),
            temperature=data["main"]["temp"],
            description=data["weather"][0]["description"],
            source=data["source"]
        )
        try:
            async with db.begin():
                    db.add(weather_record)
                    await db.flush()
                    await db.refresh(weather_record)
                
            logger.info(f"Saved weather data in db for city: {city}")
        except Exception as e:
            logger.exception("Error saving weather data in db")
        
        
    return WeatherResponse(
        city=data.get("name", city),
        temperature=data["main"]["temp"],
        description=data["weather"][0]["description"],
        source=data["source"]
    )

@app.delete("/cache/weather/{city}")
async def clear_weather_cache(city: str):
    """
    Очистити кеш для конкретного міста
    """
    cache_key = f"weather:{city.lower()}"
    await cache.delete(cache_key)

    logger.info(f"Cache cleared for {city}")
    return {"message": f"Cache cleared for {city}"}

def verify_webhook_signature(payload: bytes, signature: str) -> bool:
    """
    Верифікувати HMAC підпис webhook
    """
    expected_signature = hmac.new(
        settings.webhook_secret.encode(),
        payload,
        hashlib.sha256
    ).hexdigest()
    
    return hmac.compare_digest(signature, expected_signature)


@app.post("/webhooks/events", response_model=WebhookResponse)
async def receive_webhook(
    webhook_payload: WebhookPayload = Body(..., description="Payload вебхука"),
    x_signature: str = Header(..., description="HMAC-SHA256 підпис payload"),
    db: AsyncSession = Depends(get_session)
):
    """
    Приймає вебхук, перевіряє підпис і зберігає подію у базу.
    """
    payload_bytes = json.dumps(webhook_payload.dict(), separators=(',', ':'), sort_keys=True).encode()


    if not verify_webhook_signature(payload_bytes, x_signature):
        raise HTTPException(status_code=403, detail="Invalid signature")
    
    event = WebhookEvent(event=webhook_payload.event, payload=webhook_payload.data)
    
    db.add(event)
    await db.commit()
    await db.refresh(event)

    return WebhookResponse(status="success", message=f"Webhook {webhook_payload.event} processed")


@app.get("/exchange/latest")
async def get_latest_exchange(db: AsyncSession = Depends(get_session)):
    """
    Повертає останні курси валют з базою EUR
    """
    data = await exchange_service.get_latest(db)
   
    if "error" in data:
        raise HTTPException(status_code=400, detail=data["error"])
    
    # Save in DB
    if data.get("source") == "api":
        record = ExchangeRate(
            base_currency=data.get("base", "EUR"),
            rates=data.get("rates", {}),
        )
        try:
            async with db.begin():
                record = ExchangeRate(
                    base_currency=data.get("base", "EUR"),
                    rates=data.get("rates", {}),
                )
                db.add(record)
                await db.flush()
                await db.refresh(record)
        
                logger.info("Saved exchange rates in db")
        except Exception as e:
            logger.exception(f"Error saving exchange rates in db")
    
    return data


@app.get("/health")
async def health_check():
    """
    Перевірка здоров'я сервісу
    """
    redis_status = "connected" if cache.redis_client else "disconnected"
    return {
        "status": "healthy",
        "redis": redis_status
    }