"""OpenTelemetry tracing setup — distributed traces via Jaeger.

Traces flow: Bot handler → DB/Redis → Celery task → response.
Jaeger aggregates spans from all services (bot, worker, beat).
"""

from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.sdk.resources import Resource

try:
    from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
    _has_otlp = True
except (ImportError, ModuleNotFoundError):
    _has_otlp = False

try:
    from opentelemetry.instrumentation.requests import RequestsInstrumentor
    _has_requests_instr = True
except (ImportError, ModuleNotFoundError):
    _has_requests_instr = False

try:
    from opentelemetry.instrumentation.celery import CeleryInstrumentor
    _has_celery_instr = True
except (ImportError, ModuleNotFoundError):
    _has_celery_instr = False


def init_tracing(service_name: str, jaeger_host: str = "localhost", jaeger_port: int = 4317) -> TracerProvider:
    """Init tracing with Jaeger via OTLP/gRPC. Falls back gracefully if unavailable."""
    from loguru import logger

    resource = Resource.create({"service.name": service_name})
    trace_provider = TracerProvider(resource=resource)

    # OTLP/gRPC exporter (Jaeger 1.35+ supports OTLP)
    if _has_otlp:
        try:
            endpoint = f"{jaeger_host}:{jaeger_port}"
            exporter = OTLPSpanExporter(endpoint=endpoint, insecure=True)
            trace_provider.add_span_processor(BatchSpanProcessor(exporter))
            logger.info(f"OTLP exporter initialized: {endpoint}")
        except Exception as e:
            logger.warning(f"OTLP exporter failed: {e}. Spans collected in-memory only.")
    else:
        logger.warning("OTLP not available. Spans collected in-memory only.")

    trace.set_tracer_provider(trace_provider)

    # Auto-instrumentation
    if _has_requests_instr:
        try:
            RequestsInstrumentor().instrument()
        except Exception as e:
            logger.debug(f"Requests instrumentation skipped: {e}")
    if _has_celery_instr:
        try:
            CeleryInstrumentor().instrument()
        except Exception as e:
            logger.debug(f"Celery instrumentation skipped: {e}")

    return trace_provider


def get_tracer(name: str) -> trace.Tracer:
    return trace.get_tracer(name)
