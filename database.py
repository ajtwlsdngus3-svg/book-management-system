"""Database layer for the Book Management System using Turso (turso_serverless)."""

from __future__ import annotations

import os
import re
from contextlib import contextmanager
from datetime import datetime
from typing import Any, Callable, Dict, Iterator, List, Optional, Tuple


class DatabaseConfigError(RuntimeError):
    """Raised when Turso connection credentials are missing or invalid."""


class ValidationError(ValueError):
    """Raised when user input fails domain validation."""


class DatabaseIntegrityError(RuntimeError):
    """Raised when a database constraint (UNIQUE, FK, CHECK) is violated."""


# Type alias for dependency-injected connection factories (used in testing)
ConnectionFactory = Callable[[], Any]


SAMPLE_AUTHORS: List[Tuple[str, str]] = [
    ("한강", "노벨문학상을 수상한 대한민국의 소설가이자 시인"),
    ("김영하", "현대 한국 문학을 대표하는 소설가 겸 에세이스트"),
    ("정유정", "치밀한 서사와 심리 묘사로 유명한 한국 스릴러 작가"),
    ("유시민", "정치·경제·역사를 폭넓게 다루는 저술가이자 비평가"),
    ("히가시노 게이고", "추리·미스터리 장르를 대표하는 일본의 베스트셀러 작가"),
    ("조지 오웰", "전체주의와 권력을 날카롭게 비판한 영국의 소설가"),
    ("유발 하라리", "인류사와 미래 문명을 탐구하는 이스라엘의 역사학자"),
    ("로버트 C. 마틴", "클린 코드와 애자일 소프트웨어 개발 원칙을 전파한 엔지니어"),
    ("마틴 파울러", "리팩터링과 엔터프라이즈 아키텍처 분야의 소프트웨어 공학자"),
    ("에릭 에반스", "도메인 주도 설계(DDD)를 정립한 소프트웨어 아키텍트"),
]

SAMPLE_CATEGORIES: List[str] = [
    "컴퓨터공학",
    "데이터베이스",
    "소프트웨어공학",
    "인공지능",
    "웹개발",
    "한국소설",
    "해외소설",
    "인문학",
    "역사",
    "자기계발",
]

# (title, author_name, category_name, publisher, publish_year, isbn, quantity)
SAMPLE_BOOKS: List[Tuple[str, str, str, str, int, str, int]] = [
    ("채식주의자", "한강", "한국소설", "창비", 2007, "9788936433598", 5),
    ("소년이 온다", "한강", "한국소설", "창비", 2014, "9788936434120", 4),
    ("살인자의 기억법", "김영하", "한국소설", "문학동네", 2013, "9788954622035", 3),
    ("7년의 밤", "정유정", "한국소설", "은행나무", 2011, "9788956604992", 6),
    ("어떻게 살 것인가", "유시민", "인문학", "생각의길", 2013, "9788965132288", 4),
    ("나미야 잡화점의 기적", "히가시노 게이고", "해외소설", "현대문학", 2012, "9788972756194", 7),
    ("용의자 X의 헌신", "히가시노 게이고", "해외소설", "재인", 2006, "9788990982230", 5),
    ("1984", "조지 오웰", "해외소설", "민음사", 2003, "9788937460777", 8),
    ("사피엔스", "유발 하라리", "역사", "김영사", 2015, "9788934972464", 6),
    ("클린 코드", "로버트 C. 마틴", "소프트웨어공학", "인사이트", 2013, "9788966260959", 9),
    ("리팩터링 2판", "마틴 파울러", "컴퓨터공학", "한빛미디어", 2020, "9791162242742", 5),
    ("도메인 주도 설계", "에릭 에반스", "데이터베이스", "위키북스", 2011, "9788992939850", 3),
]


def get_turso_credentials() -> Tuple[str, str]:
    """Read Turso database URL and auth token from environment variables or Streamlit secrets."""
    url = os.getenv("TURSO_DATABASE_URL", "").strip()
    token = os.getenv("TURSO_AUTH_TOKEN", "").strip()

    if not url or not token:
        try:
            import streamlit as st

            if not url:
                url = str(st.secrets.get("TURSO_DATABASE_URL", "")).strip()
            if not token:
                token = str(st.secrets.get("TURSO_AUTH_TOKEN", "")).strip()
        except Exception:
            # Outside Streamlit runtime or when secrets.toml does not exist.
            pass

    missing = []
    if not url:
        missing.append("TURSO_DATABASE_URL")
    if not token:
        missing.append("TURSO_AUTH_TOKEN")

    if missing:
        raise DatabaseConfigError(
            "Turso 연결 정보가 설정되지 않았습니다. "
            f"누락된 항목: {', '.join(missing)}. "
            "환경변수 또는 .streamlit/secrets.toml 파일에 TURSO_DATABASE_URL과 TURSO_AUTH_TOKEN을 설정해 주세요."
        )

    return url, token


def create_turso_connection() -> Any:
    """Open a remote Turso connection via turso_serverless with foreign keys enabled."""
    url, token = get_turso_credentials()
    try:
        import turso_serverless
    except ImportError as exc:
        raise DatabaseConfigError(
            "turso_serverless 패키지가 설치되어 있지 않습니다. "
            "Python 3.10 이상 환경에서 `pip install -r requirements.txt`를 실행해 주세요."
        ) from exc

    conn = turso_serverless.connect(url, auth_token=token)
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


@contextmanager
def get_connection(connection_factory: Optional[ConnectionFactory] = None) -> Iterator[Any]:
    """Context manager that opens a DB connection with PRAGMA foreign_keys=ON and closes it safely."""
    factory = connection_factory or create_turso_connection
    conn = factory()
    try:
        conn.execute("PRAGMA foreign_keys = ON;")
        yield conn
    finally:
        conn.close()


def _rows_to_dicts(cursor: Any) -> List[Dict[str, Any]]:
    """Convert DB-API cursor rows to a list of dictionaries using cursor.description."""
    if cursor.description is None:
        return []
    columns = [col[0] for col in cursor.description]
    return [dict(zip(columns, row)) for row in cursor.fetchall()]


def _translate_integrity_error(exc: Exception) -> DatabaseIntegrityError:
    """Map driver-specific SQLite/Turso constraint errors to clear Korean messages."""
    msg = str(exc)
    lower = msg.lower()
    if "unique" in lower:
        if "isbn" in lower:
            return DatabaseIntegrityError("이미 등록된 ISBN입니다. 다른 ISBN을 입력해 주세요.")
        if "category_name" in lower:
            return DatabaseIntegrityError("이미 존재하는 카테고리명입니다.")
        return DatabaseIntegrityError("중복된 고유값이 존재하여 저장할 수 없습니다.")
    if "foreign key" in lower:
        return DatabaseIntegrityError("선택한 저자 또는 카테고리가 존재하지 않거나 참조 중입니다.")
    if "check" in lower:
        return DatabaseIntegrityError("입력값이 데이터베이스 유효성 조건(CHECK)을 만족하지 않습니다.")
    return DatabaseIntegrityError(f"데이터 무결성 오류가 발생했습니다: {msg}")


def _is_integrity_exception(exc: Exception) -> bool:
    """Detect IntegrityError across sqlite3 and turso_serverless DB-API exceptions."""
    name = type(exc).__name__.lower()
    msg = str(exc).lower()
    return (
        "integrity" in name
        or "constraint" in msg
        or "unique" in msg
        or "foreign key" in msg
        or "check constraint" in msg
    )


def validate_author_input(author_name: str, bio: str = "") -> Tuple[str, str]:
    """Validate and normalize author inputs."""
    clean_name = (author_name or "").strip()
    clean_bio = (bio or "").strip()
    if not clean_name:
        raise ValidationError("저자명을 입력해 주세요.")
    if len(clean_name) > 100:
        raise ValidationError("저자명은 100자 이하로 입력해 주세요.")
    if len(clean_bio) > 500:
        raise ValidationError("저자 소개는 500자 이하로 입력해 주세요.")
    return clean_name, clean_bio


def validate_category_input(category_name: str) -> str:
    """Validate and normalize category name."""
    clean_name = (category_name or "").strip()
    if not clean_name:
        raise ValidationError("카테고리명을 입력해 주세요.")
    if len(clean_name) > 60:
        raise ValidationError("카테고리명은 60자 이하로 입력해 주세요.")
    return clean_name


def normalize_and_validate_isbn(isbn: str) -> str:
    """Validate ISBN-10 or ISBN-13 format and return normalized digits (without hyphens)."""
    raw = (isbn or "").strip()
    if not raw:
        raise ValidationError("ISBN을 입력해 주세요.")
    if not re.fullmatch(r"[0-9Xx\-\s]+", raw):
        raise ValidationError("ISBN은 숫자와 하이픈(-)만 입력할 수 있습니다.")
    cleaned = re.sub(r"[\-\s]", "", raw).upper()
    if len(cleaned) == 10:
        if not re.fullmatch(r"\d{9}[\dX]", cleaned):
            raise ValidationError("ISBN-10 형식이 올바르지 않습니다.")
    elif len(cleaned) == 13:
        if not re.fullmatch(r"\d{13}", cleaned):
            raise ValidationError("ISBN-13은 13자리 숫자여야 합니다.")
    else:
        raise ValidationError("ISBN은 10자리 또는 13자리여야 합니다.")
    return cleaned


def validate_book_input(
    title: str,
    author_id: Any,
    category_id: Any,
    publisher: str,
    publish_year: Any,
    isbn: str,
    quantity: Any,
) -> Dict[str, Any]:
    """Validate all book fields and return normalized values."""
    clean_title = (title or "").strip()
    if not clean_title:
        raise ValidationError("도서명을 입력해 주세요.")
    if len(clean_title) > 200:
        raise ValidationError("도서명은 200자 이하로 입력해 주세요.")

    try:
        parsed_author_id = int(author_id)
        if parsed_author_id <= 0:
            raise ValueError
    except (TypeError, ValueError) as exc:
        raise ValidationError("올바른 저자를 선택해 주세요.") from exc

    try:
        parsed_category_id = int(category_id)
        if parsed_category_id <= 0:
            raise ValueError
    except (TypeError, ValueError) as exc:
        raise ValidationError("올바른 카테고리를 선택해 주세요.") from exc

    clean_publisher = (publisher or "").strip()
    if not clean_publisher:
        raise ValidationError("출판사를 입력해 주세요.")
    if len(clean_publisher) > 120:
        raise ValidationError("출판사명은 120자 이하로 입력해 주세요.")

    max_year = datetime.now().year + 1
    try:
        parsed_year = int(publish_year)
    except (TypeError, ValueError) as exc:
        raise ValidationError("출판연도는 정수로 입력해 주세요.") from exc
    if parsed_year < 1450 or parsed_year > max_year:
        raise ValidationError(f"출판연도는 1450년부터 {max_year}년 사이여야 합니다.")

    clean_isbn = normalize_and_validate_isbn(isbn)

    try:
        parsed_quantity = int(quantity)
    except (TypeError, ValueError) as exc:
        raise ValidationError("수량은 정수로 입력해 주세요.") from exc
    if parsed_quantity < 0 or parsed_quantity > 100000:
        raise ValidationError("수량은 0 이상 100,000 이하의 정수여야 합니다.")

    return {
        "title": clean_title,
        "author_id": parsed_author_id,
        "category_id": parsed_category_id,
        "publisher": clean_publisher,
        "publish_year": parsed_year,
        "isbn": clean_isbn,
        "quantity": parsed_quantity,
    }


def init_db(
    seed_samples: bool = True,
    connection_factory: Optional[ConnectionFactory] = None,
) -> None:
    """Create the 3NF schema tables, indexes, and optionally seed sample records."""
    with get_connection(connection_factory) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS AUTHORS (
                author_id INTEGER PRIMARY KEY AUTOINCREMENT,
                author_name TEXT NOT NULL,
                bio TEXT DEFAULT ''
            );
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS CATEGORIES (
                category_id INTEGER PRIMARY KEY AUTOINCREMENT,
                category_name TEXT NOT NULL UNIQUE
            );
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS BOOKS (
                book_id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                author_id INTEGER NOT NULL,
                category_id INTEGER NOT NULL,
                publisher TEXT NOT NULL,
                publish_year INTEGER NOT NULL CHECK (publish_year >= 1450),
                isbn TEXT NOT NULL UNIQUE,
                quantity INTEGER NOT NULL DEFAULT 1 CHECK (quantity >= 0),
                created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
                FOREIGN KEY (author_id) REFERENCES AUTHORS(author_id)
                    ON UPDATE CASCADE
                    ON DELETE RESTRICT,
                FOREIGN KEY (category_id) REFERENCES CATEGORIES(category_id)
                    ON UPDATE CASCADE
                    ON DELETE RESTRICT
            );
            """
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_books_title ON BOOKS(title);")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_books_publisher ON BOOKS(publisher);")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_books_author_id ON BOOKS(author_id);")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_books_category_id ON BOOKS(category_id);")

        if seed_samples:
            _seed_sample_data_in_conn(conn)

        conn.commit()


def _seed_sample_data_in_conn(conn: Any) -> None:
    """Insert initial sample data into AUTHORS, CATEGORIES, and BOOKS without duplicates."""
    # 1. Categories (UNIQUE on category_name)
    for category_name in SAMPLE_CATEGORIES:
        conn.execute(
            "INSERT OR IGNORE INTO CATEGORIES (category_name) VALUES (?);",
            (category_name,),
        )

    # 2. Authors (check by author_name to avoid duplicates across repeated calls)
    existing_authors = {
        row[0]: row[1]
        for row in conn.execute("SELECT author_name, author_id FROM AUTHORS;").fetchall()
    }
    for author_name, bio in SAMPLE_AUTHORS:
        if author_name not in existing_authors:
            conn.execute(
                "INSERT INTO AUTHORS (author_name, bio) VALUES (?, ?);",
                (author_name, bio),
            )

    author_map = {
        row[0]: row[1]
        for row in conn.execute("SELECT author_name, author_id FROM AUTHORS;").fetchall()
    }
    category_map = {
        row[0]: row[1]
        for row in conn.execute("SELECT category_name, category_id FROM CATEGORIES;").fetchall()
    }

    # 3. Books (UNIQUE on isbn)
    for title, author_name, category_name, publisher, publish_year, isbn, quantity in SAMPLE_BOOKS:
        author_id = author_map.get(author_name)
        category_id = category_map.get(category_name)
        if author_id is None or category_id is None:
            continue
        conn.execute(
            """
            INSERT OR IGNORE INTO BOOKS (
                title, author_id, category_id, publisher, publish_year, isbn, quantity
            ) VALUES (?, ?, ?, ?, ?, ?, ?);
            """,
            (title, author_id, category_id, publisher, publish_year, isbn, quantity),
        )


def seed_sample_data(connection_factory: Optional[ConnectionFactory] = None) -> None:
    """Public helper to ensure sample records exist without creating duplicates."""
    with get_connection(connection_factory) as conn:
        _seed_sample_data_in_conn(conn)
        conn.commit()


def get_statistics(connection_factory: Optional[ConnectionFactory] = None) -> Dict[str, int]:
    """Return aggregate counts for books, total copies, authors, and categories."""
    with get_connection(connection_factory) as conn:
        book_row = conn.execute(
            "SELECT COUNT(*) AS total_books, COALESCE(SUM(quantity), 0) AS total_copies FROM BOOKS;"
        ).fetchone()
        author_row = conn.execute("SELECT COUNT(*) FROM AUTHORS;").fetchone()
        category_row = conn.execute("SELECT COUNT(*) FROM CATEGORIES;").fetchone()

        return {
            "total_books": int(book_row[0]) if book_row else 0,
            "total_copies": int(book_row[1]) if book_row else 0,
            "total_authors": int(author_row[0]) if author_row else 0,
            "total_categories": int(category_row[0]) if category_row else 0,
        }


def get_all_authors(connection_factory: Optional[ConnectionFactory] = None) -> List[Dict[str, Any]]:
    """Fetch all authors ordered by name."""
    with get_connection(connection_factory) as conn:
        cursor = conn.execute(
            "SELECT author_id, author_name, bio FROM AUTHORS ORDER BY author_name ASC, author_id ASC;"
        )
        return _rows_to_dicts(cursor)


def add_author(
    author_name: str,
    bio: str = "",
    connection_factory: Optional[ConnectionFactory] = None,
) -> int:
    """Create a new author and return its author_id."""
    clean_name, clean_bio = validate_author_input(author_name, bio)
    with get_connection(connection_factory) as conn:
        existing = conn.execute(
            "SELECT author_id FROM AUTHORS WHERE LOWER(TRIM(author_name)) = LOWER(?);",
            (clean_name,),
        ).fetchone()
        if existing:
            raise DatabaseIntegrityError("이미 등록된 저자명입니다.")
        try:
            cursor = conn.execute(
                "INSERT INTO AUTHORS (author_name, bio) VALUES (?, ?);",
                (clean_name, clean_bio),
            )
            conn.commit()
            if cursor.lastrowid:
                return int(cursor.lastrowid)
            row = conn.execute("SELECT last_insert_rowid();").fetchone()
            return int(row[0])
        except Exception as exc:
            conn.rollback()
            if _is_integrity_exception(exc):
                raise _translate_integrity_error(exc) from exc
            raise


def get_all_categories(
    connection_factory: Optional[ConnectionFactory] = None,
) -> List[Dict[str, Any]]:
    """Fetch all categories ordered by name."""
    with get_connection(connection_factory) as conn:
        cursor = conn.execute(
            "SELECT category_id, category_name FROM CATEGORIES ORDER BY category_name ASC, category_id ASC;"
        )
        return _rows_to_dicts(cursor)


def add_category(
    category_name: str,
    connection_factory: Optional[ConnectionFactory] = None,
) -> int:
    """Create a new category and return its category_id."""
    clean_name = validate_category_input(category_name)
    with get_connection(connection_factory) as conn:
        try:
            cursor = conn.execute(
                "INSERT INTO CATEGORIES (category_name) VALUES (?);",
                (clean_name,),
            )
            conn.commit()
            if cursor.lastrowid:
                return int(cursor.lastrowid)
            row = conn.execute("SELECT last_insert_rowid();").fetchone()
            return int(row[0])
        except Exception as exc:
            conn.rollback()
            if _is_integrity_exception(exc):
                raise _translate_integrity_error(exc) from exc
            raise


def get_all_books(
    search_query: str = "",
    search_field: str = "전체",
    category_id: Optional[int] = None,
    connection_factory: Optional[ConnectionFactory] = None,
) -> List[Dict[str, Any]]:
    """Fetch books joined with author and category details, with optional search and category filter."""
    sql = """
        SELECT
            b.book_id,
            b.title,
            b.author_id,
            a.author_name,
            b.category_id,
            c.category_name,
            b.publisher,
            b.publish_year,
            b.isbn,
            b.quantity,
            b.created_at
        FROM BOOKS b
        INNER JOIN AUTHORS a ON b.author_id = a.author_id
        INNER JOIN CATEGORIES c ON b.category_id = c.category_id
    """
    conditions: List[str] = []
    params: List[Any] = []

    clean_query = (search_query or "").strip()
    if clean_query:
        pattern = f"%{clean_query}%"
        if search_field == "도서명":
            conditions.append("b.title LIKE ?")
            params.append(pattern)
        elif search_field == "저자명":
            conditions.append("a.author_name LIKE ?")
            params.append(pattern)
        elif search_field == "출판사":
            conditions.append("b.publisher LIKE ?")
            params.append(pattern)
        else:
            conditions.append("(b.title LIKE ? OR a.author_name LIKE ? OR b.publisher LIKE ?)")
            params.extend([pattern, pattern, pattern])

    if category_id is not None and int(category_id) > 0:
        conditions.append("b.category_id = ?")
        params.append(int(category_id))

    if conditions:
        sql += " WHERE " + " AND ".join(conditions)

    sql += " ORDER BY b.book_id DESC;"

    with get_connection(connection_factory) as conn:
        cursor = conn.execute(sql, tuple(params))
        return _rows_to_dicts(cursor)


def get_book_by_id(
    book_id: int,
    connection_factory: Optional[ConnectionFactory] = None,
) -> Optional[Dict[str, Any]]:
    """Fetch a single book by book_id with author and category names."""
    sql = """
        SELECT
            b.book_id,
            b.title,
            b.author_id,
            a.author_name,
            b.category_id,
            c.category_name,
            b.publisher,
            b.publish_year,
            b.isbn,
            b.quantity,
            b.created_at
        FROM BOOKS b
        INNER JOIN AUTHORS a ON b.author_id = a.author_id
        INNER JOIN CATEGORIES c ON b.category_id = c.category_id
        WHERE b.book_id = ?;
    """
    with get_connection(connection_factory) as conn:
        cursor = conn.execute(sql, (int(book_id),))
        rows = _rows_to_dicts(cursor)
        return rows[0] if rows else None


def add_book(
    title: str,
    author_id: Any,
    category_id: Any,
    publisher: str,
    publish_year: Any,
    isbn: str,
    quantity: Any,
    connection_factory: Optional[ConnectionFactory] = None,
) -> int:
    """Validate and insert a new book record, returning the new book_id."""
    data = validate_book_input(
        title=title,
        author_id=author_id,
        category_id=category_id,
        publisher=publisher,
        publish_year=publish_year,
        isbn=isbn,
        quantity=quantity,
    )

    with get_connection(connection_factory) as conn:
        try:
            cursor = conn.execute(
                """
                INSERT INTO BOOKS (
                    title, author_id, category_id, publisher, publish_year, isbn, quantity
                ) VALUES (?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    data["title"],
                    data["author_id"],
                    data["category_id"],
                    data["publisher"],
                    data["publish_year"],
                    data["isbn"],
                    data["quantity"],
                ),
            )
            conn.commit()
            if cursor.lastrowid:
                return int(cursor.lastrowid)
            row = conn.execute("SELECT last_insert_rowid();").fetchone()
            return int(row[0])
        except Exception as exc:
            conn.rollback()
            if _is_integrity_exception(exc):
                raise _translate_integrity_error(exc) from exc
            raise


def update_book(
    book_id: int,
    title: str,
    author_id: Any,
    category_id: Any,
    publisher: str,
    publish_year: Any,
    isbn: str,
    quantity: Any,
    connection_factory: Optional[ConnectionFactory] = None,
) -> None:
    """Validate and update an existing book record."""
    try:
        parsed_book_id = int(book_id)
        if parsed_book_id <= 0:
            raise ValueError
    except (TypeError, ValueError) as exc:
        raise ValidationError("수정할 도서 ID가 올바르지 않습니다.") from exc

    data = validate_book_input(
        title=title,
        author_id=author_id,
        category_id=category_id,
        publisher=publisher,
        publish_year=publish_year,
        isbn=isbn,
        quantity=quantity,
    )

    with get_connection(connection_factory) as conn:
        existing = conn.execute(
            "SELECT book_id FROM BOOKS WHERE book_id = ?;",
            (parsed_book_id,),
        ).fetchone()
        if not existing:
            raise ValidationError(f"도서 ID {parsed_book_id}를 찾을 수 없습니다.")

        try:
            conn.execute(
                """
                UPDATE BOOKS
                SET
                    title = ?,
                    author_id = ?,
                    category_id = ?,
                    publisher = ?,
                    publish_year = ?,
                    isbn = ?,
                    quantity = ?
                WHERE book_id = ?;
                """,
                (
                    data["title"],
                    data["author_id"],
                    data["category_id"],
                    data["publisher"],
                    data["publish_year"],
                    data["isbn"],
                    data["quantity"],
                    parsed_book_id,
                ),
            )
            conn.commit()
        except Exception as exc:
            conn.rollback()
            if _is_integrity_exception(exc):
                raise _translate_integrity_error(exc) from exc
            raise


def delete_book(
    book_id: int,
    connection_factory: Optional[ConnectionFactory] = None,
) -> Dict[str, Any]:
    """Delete a book record by book_id and return the deleted book info."""
    try:
        parsed_book_id = int(book_id)
        if parsed_book_id <= 0:
            raise ValueError
    except (TypeError, ValueError) as exc:
        raise ValidationError("삭제할 도서 ID가 올바르지 않습니다.") from exc

    with get_connection(connection_factory) as conn:
        cursor = conn.execute(
            """
            SELECT b.book_id, b.title, a.author_name, b.isbn
            FROM BOOKS b
            INNER JOIN AUTHORS a ON b.author_id = a.author_id
            WHERE b.book_id = ?;
            """,
            (parsed_book_id,),
        )
        rows = _rows_to_dicts(cursor)
        if not rows:
            raise ValidationError(f"도서 ID {parsed_book_id}를 찾을 수 없습니다.")

        try:
            conn.execute("DELETE FROM BOOKS WHERE book_id = ?;", (parsed_book_id,))
            conn.commit()
        except Exception as exc:
            conn.rollback()
            if _is_integrity_exception(exc):
                raise _translate_integrity_error(exc) from exc
            raise

        return rows[0]
