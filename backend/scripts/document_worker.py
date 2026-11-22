import argparse
import time
from app.core.config import Settings, DatabaseSettings
from app.db.session import create_database_engine, create_session_factory
from app.db.testing import create_test_database_engine
from app.services.document_index import HttpEmbeddings, MysqlIndex
from app.services.document_worker import process_one


def main():
    parser = argparse.ArgumentParser(description="知识文档处理进程")
    parser.add_argument("--target", choices=["dev", "test"], required=True)
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    engine = create_test_database_engine() if args.target == "test" else create_database_engine(DatabaseSettings())
    try:
        factory = create_session_factory(engine)
        provider, index = HttpEmbeddings(Settings()), MysqlIndex()
        while True:
            processed = process_one(factory, provider, index)
            if args.once:
                break
            if not processed:
                time.sleep(2)
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
