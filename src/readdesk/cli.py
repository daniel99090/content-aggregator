import argparse
import logging


def main():
    from . import create_app
    from .database import migrate
    from .demo import seed_demo

    parser = argparse.ArgumentParser(description="ReadDesk local content aggregator")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init-db", help="Apply Alembic migrations and optional offline demo seed")
    serve = commands.add_parser("serve", help="Run the application with Waitress")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8000)
    serve.add_argument("--initialize", action="store_true")
    commands.add_parser("worker", help="Run the dedicated periodic ingestion worker")
    once = commands.add_parser("refresh", help="Refresh one source once, or all currently due sources")
    once.add_argument("--feed-id", type=int)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    app = create_app()
    sessions = app.extensions["db_sessions"]
    if args.command == "init-db" or (args.command == "serve" and args.initialize):
        migrate(app.extensions["db_engine"])
        if app.config["SEED_DEMO"]:
            seed_demo(sessions)
        logging.info("Database initialization complete.")
    if args.command == "serve":
        from waitress import serve as run_server
        run_server(app, host=args.host, port=args.port, threads=4)
    elif args.command == "worker":
        from apscheduler.schedulers.blocking import BlockingScheduler
        from .ingestion import refresh_due
        scheduler = BlockingScheduler(timezone="UTC")
        scheduler.add_job(refresh_due, "interval", seconds=30, args=[sessions, app.config["POLL_INTERVAL_SECONDS"]],
                          max_instances=1, coalesce=True, misfire_grace_time=30, id="feed-poll")
        logging.info("Feed worker started; first due-source sweep will run in 30 seconds.")
        try:
            scheduler.start()
        except (KeyboardInterrupt, SystemExit):
            pass
    elif args.command == "refresh":
        from .ingestion import refresh_due, refresh_feed
        if args.feed_id:
            print(refresh_feed(sessions, args.feed_id, app.config["POLL_INTERVAL_SECONDS"], force=True))
        else:
            refresh_due(sessions, app.config["POLL_INTERVAL_SECONDS"])


if __name__ == "__main__":
    main()
