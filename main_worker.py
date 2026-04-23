from tezemoji.config import settings as config
from tezemoji.infrastructure.observability.logger import setup_logger
from tezemoji.infrastructure.observability.tracing import init_tracing
from tezemoji.infrastructure.queue.celery_app import app

if __name__ == "__main__":
    setup_logger()
    init_tracing(service_name=config.OTEL_WORKER_SERVICE_NAME)
    app.worker_main(["worker", "--loglevel=info"])
