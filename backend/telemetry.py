from __future__ import annotations

from opentelemetry import trace
from opentelemetry.sdk.resources import SERVICE_NAME, Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, SpanExporter


def configure_telemetry(
    service_name: str,
    exporter_type: str,
    **kwargs: str | None,
) -> None:
    """Initialise OpenTelemetry tracing. Call once at application startup.

    Only the exporter changes when switching backends — instrumentation code
    is always the same.

    Args:
        service_name:  Appears as the service name in all trace backends.
        exporter_type: One of ``console``, ``azure``.
        **kwargs:      Exporter-specific config forwarded from Settings.
    """
    resource = Resource(attributes={SERVICE_NAME: service_name})
    provider = TracerProvider(resource=resource)
    provider.add_span_processor(
        BatchSpanProcessor(_build_exporter(exporter_type, **kwargs))
    )
    trace.set_tracer_provider(provider)

    from opentelemetry.instrumentation.asyncpg import AsyncPGInstrumentor

    AsyncPGInstrumentor().instrument()


def _build_exporter(exporter_type: str, **kwargs: str | None) -> SpanExporter:
    if exporter_type == "console":
        from opentelemetry.sdk.trace.export import ConsoleSpanExporter

        return ConsoleSpanExporter()

    if exporter_type == "azure":
        # Requires: uv sync --group azure
        from azure.monitor.opentelemetry.exporter import AzureMonitorTraceExporter  # ty: ignore[unresolved-import]

        return AzureMonitorTraceExporter(
            connection_string=kwargs.get("applicationinsights_connection_string")
        )

    raise ValueError(
        f"Unknown OTEL_EXPORTER: {exporter_type!r}. Valid values: console, azure"
    )
