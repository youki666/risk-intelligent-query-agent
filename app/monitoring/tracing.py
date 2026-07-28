from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor

from app.conf.app_config import app_config
from app.core.log import logger


def init_tracing(app):
    """Initialize OpenTelemetry distributed tracing."""
    try:
        service_name = app_config.monitoring.service_name
        otlp_endpoint = app_config.monitoring.otlp_endpoint

        provider = TracerProvider()
        exporter = OTLPSpanExporter(endpoint=otlp_endpoint, insecure=True)
        provider.add_span_processor(BatchSpanProcessor(exporter))
        trace.set_tracer_provider(provider)

        FastAPIInstrumentor.instrument_app(app)

        logger.info(f"OpenTelemetry tracing initialized: {service_name} -> {otlp_endpoint}")
    except Exception as e:
        logger.warning(f"OpenTelemetry tracing init skipped: {e}")
