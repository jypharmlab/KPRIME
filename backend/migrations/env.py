"""테이블 구조 변경 이력(Alembic)의 실행 설정.

직접 실행하지 않는다. `python -m app.cli migrate` 와 `makemigration` 이 이 파일을 쓴다.
DB 주소는 앱과 같은 설정(DATABASE_URL)에서 가져온다.
"""
from alembic import context

from app.db import Base, get_engine
from app.platform import models  # noqa: F401  테이블 정의를 불러온다
from app.services import SERVICES  # noqa: F401  서비스가 가진 테이블도 함께 불러온다

with get_engine().connect() as connection:
    context.configure(
        connection=connection,
        target_metadata=Base.metadata,
        compare_type=True,
        # SQLite는 열을 고치는 명령을 지원하지 않아, 표를 새로 만들어 옮기는 방식으로 처리한다.
        render_as_batch=connection.dialect.name == "sqlite",
    )
    with context.begin_transaction():
        context.run_migrations()
