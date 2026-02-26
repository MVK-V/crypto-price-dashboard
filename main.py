import logging
from contextlib import asynccontextmanager
import httpx
import uvicorn
from fastapi import FastAPI, Query, HTTPException, Depends, Request
from fastapi.responses import JSONResponse


from crypto import CryptoService, CoinNotFoundError, CryptoData


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)



@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    control of start and end
    """

    app.state.crypto_service = CryptoService()
    app.state.http_client = httpx.AsyncClient()
    yield
    await app.state.http_client.aclose()



app = FastAPI(
    title="Crypto Price API",
    description="Professional API for tracking cryptocurrency prices with caching and retries",
    version="1.0.0",
    lifespan=lifespan
)



def get_crypto_service():
    return app.state.crypto_service


def get_http_client():
    return app.state.http_client




@app.get("/", tags=["Health"])
async def root():
    """
    server operation confirmation
    """
    return {"status": "online", "message": "Crypto Price API is running"}





@app.get("/api/v1/popular", tags=["Market Data"])
async def get_popular(service: CryptoService = Depends(get_crypto_service)):
    """
    receiving most popular coins
    """
    return {"popular_coins": service.popular_coins}



@app.exception_handler(CoinNotFoundError)
async def coin_not_found_exception_handler(request: Request, exc: CoinNotFoundError):
    """
    exception handler for not found value
    """

    logger.warning(f"Resource not found: {exc}")
    return JSONResponse(
        status_code=404,
        content={"detail": str(exc), "error_code": "COIN_NOT_FOUND"}
    )




@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """
    exception handler for critical server error
    """

    logger.error(f"GLOBAL ERROR: {str(exc)}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "detail": "A critical server error occurred.",
            "error_code": "INTERNAL_SERVER_ERROR"
        }
    )




@app.get("/api/v1/price/{coin_id}", response_model=CryptoData, tags=["Market Data"])
async def get_price(
        coin_id: str,
        include_extended: bool = Query(True),
        service: CryptoService = Depends(get_crypto_service),
        client: httpx.AsyncClient = Depends(get_http_client)
):
    """
    Get the current price
    If a server error or crash occurs  ->   FastAPI calls global handlers.
    """

    return await service.get_crypto_price(client, coin_id)



if __name__ == "__main__":

    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)