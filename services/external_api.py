import httpx
from typing import Dict
from tenacity import retry, stop_after_attempt, wait_exponential
from config import settings
from services.cache import cache
import logger_config
from logger_config import logger
from utils.circuit import CircuitBreaker
from database import get_session
from models_db import ExchangeRate
from sqlalchemy.ext.asyncio import AsyncSession

circuit = CircuitBreaker(fail_max=3, reset_timeout=20)

class WeatherService:
    def __init__(self):
        self.base_url = settings.weather_api_url
        self.api_key = settings.weather_api_key
    
    def _get_cache_key(self, city: str) -> str:
        logger.info(f"Cached weather:{city.lower()}")
        return f"weather:{city.lower()}"
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10)
    )
    async def _fetch_from_api(self, city: str) -> Dict:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(
                self.base_url,
                params={
                    "q": city,
                    "appid": self.api_key,
                    "units": "metric"
                }
            )
            response.raise_for_status()
            return response.json()
    
    async def get_weather(self, city: str) -> Dict:
        cache_key = self._get_cache_key(city)
        cached_data = await cache.get(cache_key)
        
        if cached_data:
            logger.info(f"Cache hit for {city}")
            cached_data["source"] = "cache"
            return cached_data
        
        logger.info(f"Cache miss for {city}, fetching from API")

        try:
            data = await circuit.call(self._fetch_from_api, city)
            data["source"] = "api"

            await cache.set(cache_key, data)
            
            return data
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                return {"error": "City not found"}
            raise

        except RuntimeError:
            return {"error": "Upstream service unavailable (circuit open)"}
        except httpx.TimeoutException:
            return {"error": "Request timeout"}
        except Exception as e:
            return {"error": str(e)}

class ExchangeService:
    def __init__(self):
        self.base_url = settings.exchange_api_url.rstrip("/")
        self.api_key = settings.exchange_api_key
        self.circuit = CircuitBreaker(fail_max=3, reset_timeout=30)

    # ---------------- CACHE KEYS ----------------

    def _key_latest(self) -> str:
        return "exchange:latest"

    def _key_convert(self, base: str, target: str, amount: float) -> str:
        return f"exchange:convert:{base.lower()}:{target.lower()}:{amount}"

    # ---------------- /latest ----------------

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=10))
    async def _fetch_latest(self) -> dict:
        async with httpx.AsyncClient(timeout=10.0) as client:
            url = f"{self.base_url}/latest"

            params = {
                "access_key": self.api_key,
                "symbols": "USD,EUR,UAH,PLN",
            }

            resp = await client.get(url, params=params)
            resp.raise_for_status()
            return resp.json()

    async def get_latest(self, db: AsyncSession) -> dict:
        cache_key = self._key_latest()
        cached = await cache.get(cache_key)

        if isinstance(cached, dict):
            cached["source"] = "cache"
            return cached

        # ---- Fetch from API with circuit breaker ---
        try:
            data = await self.circuit.call(self._fetch_latest)
        except Exception as e:
            logger.exception("Failed to fetch latest rates")
            return {"error": str(e)}

        if not isinstance(data, dict):
            return {"error": "Invalid API response"}

        data["source"] = "api"

        # ---- Cache result ----
        await cache.set(cache_key, data)

        # ---- Save to DB ----
        try:
            record = ExchangeRate(
                base_currency=data.get("base", "EUR"),
                rates=data.get("rates", {})
            )
            db.add(record)
            await db.commit()
            await db.refresh(record)
        except Exception:
            logger.exception("Failed to save latest exchange to DB")

        return data

        
weather_service = WeatherService()
exchange_service = ExchangeService()