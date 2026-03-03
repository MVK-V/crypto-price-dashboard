# CryptoPulse Engine
> High-performance asynchronous service for resilient cryptocurrency market data ingestion.

---

##  Outline
* [Overview](#overview)
* [Architecture & Core Logic](#architecture--core-logic)
* [Technical Specifications](#technical-specifications)
* [Installation for Users](#installation-for-users)
* [Installation for Developers](#installation-for-developers)
* [Contributor Expectations](#contributor-expectations)
* [Known Issues](#known-issues)

---

##  Overview
**CryptoPulse Engine** is a backend service engineered to address the instability of public cryptocurrency APIs. It implements a robust asynchronous pipeline to fetch, validate, and (planned) persist market data. The project prioritizes **system uptime** and **data integrity** over simple fetching by utilizing professional-grade error-handling and concurrency management.

##  Architecture & Core Logic
The system's reliability is built on three technical pillars:

1.  **Concurrency Management**: Uses `asyncio.Semaphore` to strictly limit simultaneous outgoing requests. This prevents IP-rate-limit triggers and ensures polite API consumption.
2.  **Resilience Layer**: Implemented **Exponential Backoff** logic. In the event of `429 (Too Many Requests)` or `5xx (Server Error)`, the system intelligently pauses and retries with increasing delays.
3.  **Non-blocking I/O**: Full leverage of `FastAPI` and `httpx` ensures the server remains responsive to new requests even while managing multiple pending upstream API calls.

##  Technical Specifications
* **Language**: `Python 3.12+`
* **Framework**: `FastAPI` (ASGI)
* **HTTP Client**: `HTTPX` (Asynchronous)
* **Concurrency Model**: Task-based via `asyncio`
* **Data Validation**: Strict `JSON` parsing

---

##  Installation for Users
For running the service as a production-ready tool using Docker Compose.

1.  **Clone the repository**:
    ```bash
    git clone https://github.com/MVK-V/crypto-price-dashboard.git
    cd crypto-price-dashboard
    ```
2.  **Run via Docker Compose**:
    ```bash
    # Build and start the container in detached mode
    docker-compose up --build -d
    ```
3.  **Access API**: 
    * **Interactive Swagger UI**: Navigate to [http://localhost:8000/docs](http://localhost:8000/docs)
    * **Alternative Redoc**: [http://localhost:8000/redoc](http://localhost:8000/redoc)

##  Installation for Developers
For local development, debugging, and testing in **PyCharm**.

1.  **Create a Virtual Environment**:
    ```bash
    cd crypto-price-dashboard
    python -m venv .venv
    source .venv/bin/activate  # On Windows: .venv\Scripts\activate
    ```
2.  **Install Dependencies**:
    ```bash
    pip install -r requirements.txt
    ```
3.  **Environment Setup**: 
    Create a `.env` file in the root directory for local configurations.
4.  **Run in Development Mode (Hot-Reload)**:
    ```bash
    uvicorn main:app --reload
    ```

---

##  Contributor Expectations
* **Code Quality**: Adherence to **PEP 8** standards.
* **Async Integrity**: Use of blocking libraries (e.g., `requests`) is prohibited. All network I/O must use `httpx`.
* **Self-Documentation**: All new endpoints must include Python type hints for automatic OpenAPI (Swagger) generation.
* **Error Handling**: New features must integrate with existing `Exception` handlers to prevent service crashes.

## ️ Known Issues
* **Public API Rate Limits**: Despite semaphores, high-frequency polling on public API tiers may result in temporary `429` status codes.
* **Connection Pooling**: Initial requests may show slightly higher latency during connection pool warm-up.
* **Memory Overhead**: Processing extremely large JSON payloads (e.g., full market dumps) can lead to temporary spikes in RAM usage.

---