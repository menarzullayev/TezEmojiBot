from tezemoji.infrastructure.observability.logger import setup_logger
from tezemoji.infrastructure.queue.celery_app import app

if __name__ == "__main__":
    setup_logger()
    app.worker_main(["worker", "--loglevel=info"])
