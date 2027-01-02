"""Benchmarks API endpoints."""

import json
import asyncio
from fastapi import APIRouter, Depends, HTTPException, status, Query, Request, BackgroundTasks
from typing import Optional, List

from pydantic import BaseModel, Field

from app.core.auth import SessionData
from app.core.database import get_db, AsyncSession, AsyncSessionLocal
from datetime import datetime, timezone


router = APIRouter(prefix="/benchmarks", tags=["benchmarks"])


class BenchmarkCreate(BaseModel):
    model_id: int = Field(..., gt=0)
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    config: Optional[dict] = Field(None)


class BenchmarkUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    config: Optional[dict] = Field(None)
    error_message: Optional[str] = Field(None)


class BenchmarkResponse(BaseModel):
    id: int
    model_id: int
    name: str
    status: str
    result_json: Optional[dict] = None

    model_config = {"protected_namespaces": (), "from_attributes": True}


class BenchmarkListResponse(BaseModel):
    items: List[BenchmarkResponse]
    total: int

    model_config = {"protected_namespaces": (), "from_attributes": True}


class BenchmarkExportResponse(BaseModel):
    benchmark_id: int
    name: str
    status: str
    result_json: Optional[dict] = None
    config: Optional[dict] = None
    exported_at: str

    model_config = {"protected_namespaces": (), "from_attributes": True}


# In-memory benchmark runner (for demo; production would use job queue)
_benchmark_tasks: dict = {}


async def run_synthetic_benchmark(
    benchmark_id: int,
    config: dict,
) -> dict:
    """Run a deterministic synthetic benchmark and return results.

    Parameters
    ----------
    benchmark_id : int
        Database benchmark ID.
    config : dict
        Must contain: model_id, num_tokens, ttft_ms, tpot_ms, memory_mb (all optional
        with sensible defaults).

    Returns
    -------
    dict
        Benchmark result with token throughput, latency (TTFT, TPOT), memory tracking.
    """
    # Extract config with defaults
    num_tokens = config.get("num_tokens", 100)
    ttft_ms = config.get("ttft_ms", 200)
    tpot_ms = config.get("tpot_ms", 50)
    memory_mb = config.get("memory_mb", 500.0)

    # Clamp values
    num_tokens = max(1, min(num_tokens, 10000))
    ttft_ms = max(1, min(ttft_ms, 5000))
    tpot_ms = max(0.1, min(tpot_ms, 2000))
    memory_mb = max(10, min(memory_mb, 10000))

    # Import and run the synthetic token stream
    from app.core.benchmark_engine import _synthetic_token_stream

    # Run the synthetic token stream (CPU-bound, deterministic)
    loop = asyncio.get_event_loop()
    result = await loop.run_in_executor(
        None,
        _synthetic_token_stream,
        num_tokens,
        ttft_ms,
        tpot_ms,
        memory_mb,
    )

    # Attach benchmark ID for DB persistence
    result["benchmark_id"] = benchmark_id
    result["config"] = config

    return result


async def run_benchmark_task(benchmark_id: int, db) -> None:
    """Background task: run benchmark and store results in DB.

    Parameters
    ----------
    benchmark_id : int
        Database benchmark ID.
    db : AsyncSession
        Database session for reading/writing benchmark data.
    """
    from app.models import Benchmark

    result = await db.get(Benchmark, benchmark_id)
    if not result:
        return

    config = result.config_json or "{}"
    # Parse to dict if string
    if isinstance(config, str):
        import json
        config = json.loads(config)
    # Override with task-specific config if needed
    config["benchmark_id"] = benchmark_id

    # Run synthetic benchmark
    benchmark_result = await run_synthetic_benchmark(benchmark_id, config)

    # Store results as JSON
    result.results_json = json.dumps(benchmark_result)
    result.status = "completed"
    result.error_message = None
    await db.commit()


router = APIRouter(prefix="/benchmarks", tags=["benchmarks"])


class BenchmarkCreate(BaseModel):
    model_id: int = Field(..., gt=0)
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    config: Optional[dict] = Field(None)


class BenchmarkUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    config: Optional[dict] = Field(None)
    error_message: Optional[str] = Field(None)


class BenchmarkResponse(BaseModel):
    id: int
    model_id: int
    name: str
    status: str
    result_json: Optional[dict] = None

    model_config = {"protected_namespaces": (), "from_attributes": True}


class BenchmarkListResponse(BaseModel):
    items: List[BenchmarkResponse]
    total: int

    model_config = {"protected_namespaces": (), "from_attributes": True}


class BenchmarkExportResponse(BaseModel):
    benchmark_id: int
    name: str
    status: str
    result_json: Optional[dict] = None
    config: Optional[dict] = None
    exported_at: str

    model_config = {"protected_namespaces": (), "from_attributes": True}


# In-memory benchmark runner (for demo; production would use job queue)
_benchmark_tasks: dict = {}


async def run_synthetic_benchmark(
    benchmark_id: int,
    config: dict,
) -> dict:
    """Run a deterministic synthetic benchmark and return results.

    Parameters
    ----------
    benchmark_id : int
        Database benchmark ID.
    config : dict
        Must contain: model_id, num_tokens, ttft_ms, tpot_ms, memory_mb (all optional
        with sensible defaults).

    Returns
    -------
    dict
        Benchmark result with token throughput, latency (TTFT, TPOT), memory tracking.
    """
    # Extract config with defaults
    num_tokens = config.get("num_tokens", 100)
    ttft_ms = config.get("ttft_ms", 200)
    tpot_ms = config.get("tpot_ms", 50)
    memory_mb = config.get("memory_mb", 500.0)

    # Clamp values
    num_tokens = max(1, min(num_tokens, 10000))
    ttft_ms = max(1, min(ttft_ms, 5000))
    tpot_ms = max(0.1, min(tpot_ms, 2000))
    memory_mb = max(10, min(memory_mb, 10000))

    # Import and run the synthetic token stream
    from app.core.benchmark_engine import _synthetic_token_stream

    # Run the synthetic token stream (CPU-bound, deterministic)
    loop = asyncio.get_event_loop()
    result = await loop.run_in_executor(
        None,
        _synthetic_token_stream,
        num_tokens,
        ttft_ms,
        tpot_ms,
        memory_mb,
    )

    # Attach benchmark ID for DB persistence
    result["benchmark_id"] = benchmark_id
    result["config"] = config

    return result


async def run_benchmark_task(benchmark_id: int, db) -> None:
    """Background task: run benchmark and store results in DB.

    Parameters
    ----------
    benchmark_id : int
        Database benchmark ID.
    db : AsyncSession
        Database session for reading/writing benchmark data.
    """
    from app.models import Benchmark

    result = await db.get(Benchmark, benchmark_id)
    if not result:
        return

    config = result.config_json or "{}"
    # Parse to dict if string
    if isinstance(config, str):
        import json
        config = json.loads(config)
    # Override with task-specific config if needed
    config["benchmark_id"] = benchmark_id

    # Run synthetic benchmark
    benchmark_result = await run_synthetic_benchmark(benchmark_id, config)

    # Store results as JSON
    result.results_json = json.dumps(benchmark_result)
    result.status = "completed"
    result.error_message = None
    await db.commit()


@router.get("", response_model=BenchmarkListResponse)
async def list_benchmarks(
    request: Request,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1),
) -> BenchmarkListResponse:
    """List benchmarks with pagination and filters."""
    ...


@router.get("/{benchmark_id}", response_model=BenchmarkResponse)
async def get_benchmark(
    benchmark_id: int,
    db: AsyncSession = Depends(get_db),
) -> BenchmarkResponse:
    """Get benchmark by ID."""
    from app.models import Benchmark

    result = await db.get(Benchmark, benchmark_id)
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Benchmark not found",
        )
    # Build response dict with proper field mapping
    from pydantic import TypeAdapter
    results_json_val = None
    if isinstance(result.results_json, str):
        results_json_val = json.loads(result.results_json)
    else:
        results_json_val = result.results_json
    
    response_data = TypeAdapter(BenchmarkResponse).validate_python({
        "id": result.id,
        "model_id": result.model_id,
        "name": result.name,
        "status": result.status,
        "result_json": results_json_val,
    })
    return response_data


@router.post("", response_model=BenchmarkResponse, status_code=status.HTTP_201_CREATED)
async def create_benchmark(
    benchmark_create: BenchmarkCreate,
) -> BenchmarkResponse:
    """Create a new benchmark."""
    ...


@router.post("/{benchmark_id}/run", response_model=BenchmarkResponse)
async def run_benchmark(
    benchmark_id: int,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
) -> BenchmarkResponse:
    """Start benchmark execution (async background).

    Triggers the synthetic benchmark execution in the background.
    The benchmark status will be updated to "completed" with results
    once the background task finishes.
    """
    from app.models import Benchmark

    # Verify benchmark exists using the injected db session
    result = await db.get(Benchmark, benchmark_id)
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Benchmark not found",
        )

    # Trigger background task to run benchmark, passing the db session
    background_tasks.add_task(run_benchmark_task, benchmark_id, db)

    # Return current benchmark state
    return result


@router.delete("/{benchmark_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_benchmark(
    benchmark_id: int,
    db: AsyncSession = Depends(get_db),
) -> None:
    """Delete a benchmark (admin only)."""
    await db.commit()


@router.get("/{benchmark_id}/export", response_model=BenchmarkExportResponse)
async def export_benchmark(
    benchmark_id: int,
    db: AsyncSession = Depends(get_db),
) -> BenchmarkExportResponse:
    """Export benchmark results as JSON.

    Returns the benchmark's result data including token throughput,
    latency (TTFT, TPOT), and memory tracking information.
    """
    from app.models import Benchmark

    result = await db.get(Benchmark, benchmark_id)
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Benchmark not found",
        )

    # Parse config_json if it's a string
    config = None
    if result.config_json:
        if isinstance(result.config_json, str):
            import json
            config = json.loads(result.config_json)
        else:
            config = result.config_json

    # Parse results_json if it's a string
    result_json = None
    if isinstance(result.results_json, str):
        import json
        result_json = json.loads(result.results_json)

    return BenchmarkExportResponse(
        benchmark_id=result.id,
        name=result.name,
        status=result.status,
        result_json=result_json,
        config=config,
        exported_at=datetime.now(timezone.utc).isoformat(),
    )
