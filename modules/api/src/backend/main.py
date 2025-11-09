import uvicorn
from contextlib import asynccontextmanager
from fastapi.middleware.cors import CORSMiddleware
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from .utils import log
from .routes.base import router as base_router
from .routes.shipments import router as shipments_router
from .routes.issues import router as issues_router
from .routes.dashboard import router as dashboard_router
from . import conf
from .init import init, deinit

log.init(conf.get_log_level())
logger = log.get_logger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Initialize Couchbase connection
    try:
        from .db.couchbase import get_connection
        connection = get_connection()
        connection.initialize()
        logger.info("Couchbase connection initialized")
        app.state.couchbase_client = connection
    except Exception as e:
        logger.error(f"Failed to initialize Couchbase connection: {e}")
        # Don't fail startup - let endpoints handle missing connection
    
    # Initialize Temporal client and worker
    try:
        from .temporal.client import TemporalClient, TemporalConfig
        from .temporal.worker import start_worker
        
        # Create and connect Temporal client
        temporal_host = conf.env.parse(conf.EnvVarSpec(id="TEMPORAL_HOST", default="localhost"))
        temporal_port = conf.env.parse(conf.EnvVarSpec(id="TEMPORAL_PORT", default="7233"))
        
        temporal_config = TemporalConfig(
            host=f"{temporal_host}:{temporal_port}",
            namespace=conf.env.parse(conf.EnvVarSpec(id="TEMPORAL_NAMESPACE", default="default")),
            task_queue=conf.env.parse(conf.EnvVarSpec(id="TEMPORAL_TASK_QUEUE", default="shipment-tracking")),
        )
        
        temporal_client = TemporalClient(temporal_config)
        await temporal_client.connect()
        app.state.temporal_client = temporal_client
        
        # Start the Temporal worker
        temporal_worker = await start_worker(temporal_client.client, temporal_config)
        app.state.temporal_worker = temporal_worker
        
        logger.info("Temporal client and worker initialized successfully")
        
    except Exception as e:
        logger.error(f"Failed to initialize Temporal client/worker: {e}")
        logger.warning("Continuing without Temporal - workflows will not be available")
        # Don't fail startup - allow API to run without Temporal
    
    # Initialize PostgreSQL client if enabled
    if conf.USE_POSTGRES:
        from .clients.postgres import PostgresClient
        from sqlmodel import SQLModel
        # Import models to register them with SQLModel
        from .db import models  # noqa: F401

        postgres_config = conf.get_postgres_conf()
        pool_config = conf.get_postgres_pool_conf()
        app.state.postgres_client = PostgresClient(postgres_config, pool_config)
        await app.state.postgres_client.initialize()
        await app.state.postgres_client.init_connection()

        # Create tables after connection is established
        await app.state.postgres_client.create_tables(SQLModel.metadata)

    # Initialize auth client if enabled
    if conf.USE_AUTH:
        from .utils import auth
        app.state.auth_client = auth.AuthClient(conf.get_auth_config())
    else:
        logger.warning("Authentication is disabled (set USE_AUTH to enable)")

    # Initialize Twilio client if enabled
    if conf.USE_TWILIO:
        from .clients.twilio import TwilioClient
        twilio_config = conf.get_twilio_conf()
        app.state.twilio_client = TwilioClient(twilio_config)
        await app.state.twilio_client.initialize()
        await app.state.twilio_client.init_connection()

    # Initialize all registered components
    await init(app)
    
    # Start the event broadcaster for real-time SSE updates
    try:
        from .utils.event_broadcaster import start_event_broadcaster
        await start_event_broadcaster()
        logger.info("Event broadcaster started for real-time SSE updates")
    except Exception as e:
        logger.error(f"Failed to start event broadcaster: {e}")
        # Don't fail startup - SSE will still work, just without automatic broadcasts

    yield

    # Stop the event broadcaster
    try:
        from .utils.event_broadcaster import stop_event_broadcaster
        await stop_event_broadcaster()
        logger.info("Event broadcaster stopped")
    except Exception as e:
        logger.error(f"Error stopping event broadcaster: {e}")
    
    # Stop Temporal worker
    if hasattr(app.state, 'temporal_worker'):
        try:
            await app.state.temporal_worker.stop()
            logger.info("Temporal worker stopped")
        except Exception as e:
            logger.error(f"Error stopping Temporal worker: {e}")
    
    # Close Temporal client
    if hasattr(app.state, 'temporal_client'):
        try:
            await app.state.temporal_client.close()
            logger.info("Temporal client closed")
        except Exception as e:
            logger.error(f"Error closing Temporal client: {e}")

    # Deinitialize all registered components
    await deinit(app)
    
    # Clean up Couchbase connection
    if hasattr(app.state, 'couchbase_client'):
        try:
            app.state.couchbase_client.close()
            logger.info("Couchbase connection closed")
        except Exception as e:
            logger.error(f"Error closing Couchbase connection: {e}")

    # Clean up PostgreSQL client if enabled
    if conf.USE_POSTGRES:
        await app.state.postgres_client.close()

    # Clean up Twilio client if enabled
    if conf.USE_TWILIO:
        await app.state.twilio_client.close()

app = FastAPI(
    title="Shipment Tracking API",
    version="0.1.0",
    description="API for tracking shipments with Temporal workflow integration",
    docs_url="/docs",
    lifespan=lifespan,
    debug=conf.get_http_expose_errors(),
)

# Add CORS middleware first (it should be first in the middleware stack)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify actual frontend origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Error handling middleware
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Handle validation errors with detailed error messages."""
    logger.warning(f"Validation error on {request.url}: {exc.errors()}")
    return JSONResponse(
        status_code=422,
        content={
            "detail": exc.errors(),
            "body": exc.body,
            "message": "Request validation failed"
        }
    )

@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    """Handle HTTP exceptions with proper logging."""
    if exc.status_code >= 500:
        logger.error(f"HTTP {exc.status_code} error on {request.url}: {exc.detail}")
    else:
        logger.warning(f"HTTP {exc.status_code} error on {request.url}: {exc.detail}")
    
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "detail": exc.detail,
            "status_code": exc.status_code
        }
    )

@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    """Handle unexpected exceptions."""
    logger.error(f"Unexpected error on {request.url}: {str(exc)}", exc_info=True)
    
    # Only expose error details in development
    if conf.get_http_expose_errors():
        detail = str(exc)
    else:
        detail = "Internal server error"
    
    return JSONResponse(
        status_code=500,
        content={
            "detail": detail,
            "status_code": 500
        }
    )

# Include routers
app.include_router(base_router)
app.include_router(shipments_router)
app.include_router(issues_router)
app.include_router(dashboard_router)

def main() -> None:
    if not conf.validate():
        raise ValueError("Invalid configuration.")

    http_conf = conf.get_http_conf()
    logger.info(f"Starting API on port {http_conf.port}")
    uvicorn.run(
        "backend.main:app",
        host=http_conf.host,
        port=http_conf.port,
        reload=http_conf.autoreload,
        log_level="info",
        log_config=None
    )
