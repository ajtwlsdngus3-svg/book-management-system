# 웹 기반 도서 관리 시스템 (Book Management System)

Python, Streamlit, 그리고 SQLite 호환 클라우드 데이터베이스인 **Turso**(`turso_serverless`)를 사용하여 구현한 3NF 정규화 기반 도서 관리 웹 애플리케이션입니다.

---

## 1. 프로젝트 구조

```text
book_management_system/
├── app.py              # Streamlit 웹 대시보드 UI (조회, 등록, 수정, 삭제, 통계)
├── database.py         # Turso 원격 연결, 3NF 스키마, 샘플 시딩, CRUD 및 입력값 검증
├── requirements.txt    # 패키지 의존성 목록
└── README.md           # 프로젝트 문서, DB 설계(3NF), 실행 및 배포 가이드
```

---

## 2. 데이터베이스 설계 및 3NF 정규화

### 테이블 구조 (3개 테이블)

1. **`AUTHORS` (저자)**
   - `author_id` (`INTEGER PRIMARY KEY AUTOINCREMENT`): 저자 고유 식별자 (PK)
   - `author_name` (`TEXT NOT NULL`): 저자명
   - `bio` (`TEXT DEFAULT ''`): 저자 소개

2. **`CATEGORIES` (카테고리)**
   - `category_id` (`INTEGER PRIMARY KEY AUTOINCREMENT`): 카테고리 고유 식별자 (PK)
   - `category_name` (`TEXT NOT NULL UNIQUE`): 카테고리명 (중복 불가)

3. **`BOOKS` (도서)**
   - `book_id` (`INTEGER PRIMARY KEY AUTOINCREMENT`): 도서 고유 식별자 (PK)
   - `title` (`TEXT NOT NULL`): 도서명
   - `author_id` (`INTEGER NOT NULL`): 저자 외래키 (FK → `AUTHORS.author_id`)
   - `category_id` (`INTEGER NOT NULL`): 카테고리 외래키 (FK → `CATEGORIES.category_id`)
   - `publisher` (`TEXT NOT NULL`): 출판사
   - `publish_year` (`INTEGER NOT NULL CHECK (publish_year >= 1450)`): 출판연도
   - `isbn` (`TEXT NOT NULL UNIQUE`): ISBN-10 또는 ISBN-13 (중복 불가)
   - `quantity` (`INTEGER NOT NULL DEFAULT 1 CHECK (quantity >= 0)`): 보유 수량
   - `created_at` (`TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))`): 등록 일시

### 관계 (ERD)

```text
AUTHORS (1) ──────< (N) BOOKS (N) >────── (1) CATEGORIES
```

- `AUTHORS` 1 : N `BOOKS` (`ON UPDATE CASCADE`, `ON DELETE RESTRICT`)
- `CATEGORIES` 1 : N `BOOKS` (`ON UPDATE CASCADE`, `ON DELETE RESTRICT`)
- 매 DB 연결 시 `PRAGMA foreign_keys = ON;`을 실행하여 외래키 무결성을 강제합니다.

### 제3정규형(3NF) 검토

- **1NF (제1정규형):** 모든 테이블의 각 속성이 원자값(Atomic Value)만 저장하며 반복 그룹이 없습니다.
- **2NF (제2정규형):** 세 테이블 모두 단일 컬럼 기본키(`author_id`, `category_id`, `book_id`)를 사용하므로 복합키에 의한 부분 함수 종속이 존재하지 않습니다.
- **3NF (제3정규형):** `BOOKS` 테이블에서 `author_id`를 통해 결정되는 저자 정보(`author_name`, `bio`)는 `AUTHORS` 테이블로, `category_id`를 통해 결정되는 `category_name`은 `CATEGORIES` 테이블로 분리하여 비-키 속성 간의 이행적 함수 종속(Transitive Dependency)을 제거했습니다.

---

## 3. 주요 기능

- **대시보드 통계:** 전체 도서 종수, 총 보유 권수, 등록 저자 수, 카테고리 수 실시간 집계
- **도서 전체 조회 및 검색:** 도서명 / 저자명 / 출판사 / 전체 통합 검색 및 카테고리 필터
- **도서 등록:** 기존 저자·카테고리 선택 등록 및 새 저자·카테고리 즉시 추가 지원
- **도서 수정:** 기존 도서 선택 시 현재 정보를 자동 로드하여 수정 저장
- **도서 삭제:** 삭제 대상 정보 요약 확인 및 동의 체크박스를 통한 2단계 삭제 확인
- **입력값 검증 및 보안:** 빈 값·ISBN 형식·출판연도 범위·수량 음수 검증, SQL 매개변수 바인딩(`?`), `UNIQUE`/`FOREIGN KEY` 오류 한국어 안내

---

## 4. Turso 연결 정보 설정 방법

> `turso-serverless` 드라이버는 **Python 3.10 이상**을 요구합니다.

### 1) Turso 데이터베이스 및 토큰 발급
[Turso 공식 사이트](https://turso.tech) 또는 Turso CLI를 이용해 데이터베이스를 생성하고 URL과 인증 토큰을 발급받습니다.

```bash
# Turso CLI 예시
turso db create book-management-db
turso db show book-management-db --url
turso db tokens create book-management-db
```

### 2) 로컬 설정 방법 (택 1)

**방법 A: `.streamlit/secrets.toml` 파일 생성 (권장)**
프로젝트 루트에 `.streamlit/secrets.toml` 파일을 만들고 아래 내용을 입력합니다. (Git에 커밋하지 않도록 `.gitignore`에 추가하세요.)

```toml
TURSO_DATABASE_URL = "libsql://<your-db-name>-<your-org>.turso.io"
TURSO_AUTH_TOKEN = "<your-turso-auth-token>"
```

**방법 B: 환경변수 설정 (Windows PowerShell)**

```powershell
$env:TURSO_DATABASE_URL = "libsql://<your-db-name>-<your-org>.turso.io"
$env:TURSO_AUTH_TOKEN = "<your-turso-auth-token>"
```

---

## 5. 로컬 실행 방법

```bash
# Python 3.10 이상 환경 권장
pip install -r requirements.txt
streamlit run app.py
```

최초 실행 시 테이블이 자동 생성되며 `AUTHORS` 10건, `CATEGORIES` 10건, `BOOKS` 12건의 샘플 데이터가 중복 없이 초기화됩니다.

---

## 6. GitHub 및 Streamlit Community Cloud 배포

1. 소스 코드(`app.py`, `database.py`, `requirements.txt`, `README.md`)를 GitHub 저장소에 Push합니다. (`.streamlit/secrets.toml` 등 비밀정보 파일은 제외)
2. [Streamlit Community Cloud](https://share.streamlit.io/)에 로그인 후 **New app**을 클릭합니다.
3. GitHub 저장소와 브랜치, 메인 파일 경로(`app.py`)를 선택합니다.
4. **Advanced settings**에서 Python 버전을 **3.11** (또는 3.10 이상)으로 선택합니다.
5. **Secrets** 입력란에 아래와 같이 Turso 접속 정보를 등록한 뒤 **Deploy**를 클릭합니다.

```toml
TURSO_DATABASE_URL = "libsql://<your-db-name>-<your-org>.turso.io"
TURSO_AUTH_TOKEN = "<your-turso-auth-token>"
```
