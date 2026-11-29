from __future__ import annotations

"""OpenTelemetry tracing setup — production-safe OTLP export to Jaeger."""

from collections.abc import Mapping
from typing import Dict, List, Optional, Union, cast

import structlog
from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.sdk.trace.sampling import ALWAYS_OFF, ALWAYS_ON, ParentBased, TraceIdRatioBased

from tezemoji.config import settings as config

logger = structlog.get_logger(__name__)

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


_instrumentation_done = False
ResourceValue = Union[str, bool, int, float, List[str], List[bool], List[int], List[float]]


def _parse_resource_attributes(raw: str) -> Dict[str, str]:
    attrs: Dict[str, str] = {}
    for item in raw.split(","):
        item = item.strip()
        if not item or "=" not in item:
            continue
        key, value = item.split("=", 1)
        key = key.strip()
        value = value.strip()
        if key and value:
            attrs[key] = value
    return attrs


def _build_sampler(name: str, ratio: float):
    normalized = name.strip().lower()
    ratio = max(0.0, min(1.0, ratio))

    if normalized == "always_off":
        return ALWAYS_OFF
    if normalized == "traceidratio":
        return TraceIdRatioBased(ratio)
    if normalized == "parentbased_traceidratio":
        return ParentBased(TraceIdRatioBased(ratio))
    return ALWAYS_ON


def _build_resource(service_name: str) -> Resource:
    attrs: Dict[str, ResourceValue] = {
        "service.name": service_name,
        "service.version": config.SERVICE_VERSION,
        "deployment.environment": config.DEPLOYMENT_ENVIRONMENT,
    }
    attrs.update(_parse_resource_attributes(config.OTEL_RESOURCE_ATTRIBUTES))
    return Resource.create(dict(cast(Mapping[str, ResourceValue], attrs)))


def _instrument_once() -> None:
    global _instrumentation_done
    if _instrumentation_done:
        return

    if _has_requests_instr:
        try:
            RequestsInstrumentor().instrument()
        except Exception as exc:
            logger.debug("requests_instrumentation_skipped", error=str(exc))
    if _has_celery_instr:
        try:
            CeleryInstrumentor().instrument()
        except Exception as exc:
            logger.debug("celery_instrumentation_skipped", error=str(exc))

    _instrumentation_done = True


def init_tracing(service_name: Optional[str] = None) -> TracerProvider:
    """Initialize tracing for the current process with OTLP export if configured."""
    service_name = service_name or config.OTEL_SERVICE_NAME
    trace_provider = TracerProvider(
        resource=_build_resource(service_name),
        sampler=_build_sampler(config.OTEL_TRACES_SAMPLER, config.OTEL_TRACES_SAMPLER_ARG),
    )

    if _has_otlp and config.OTEL_EXPORTER_OTLP_ENDPOINT:
        try:
            exporter = OTLPSpanExporter(
                endpoint=config.OTEL_EXPORTER_OTLP_ENDPOINT,
                insecure=config.OTEL_EXPORTER_OTLP_INSECURE,
            )
            trace_provider.add_span_processor(BatchSpanProcessor(exporter))
            logger.info(
                "otlp_exporter_initialized",
                service_name=service_name,
                endpoint=config.OTEL_EXPORTER_OTLP_ENDPOINT,
            )
        except Exception as exc:
            logger.warning("otlp_exporter_failed", service_name=service_name, error=str(exc))
    else:
        logger.warning("otlp_exporter_unavailable_spans_local", service_name=service_name)

    trace.set_tracer_provider(trace_provider)
    _instrument_once()

    return trace_provider


def get_tracer(name: str) -> trace.Tracer:
    return trace.get_tracer(name)
