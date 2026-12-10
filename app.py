"""Streamlit web dashboard for the Book Management System."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List

import pandas as pd
import streamlit as st

from database import (
    DatabaseConfigError,
    DatabaseIntegrityError,
    ValidationError,
    add_author,
    add_book,
    add_category,
    delete_book,
    get_all_authors,
    get_all_books,
    get_all_categories,
    get_book_by_id,
    get_statistics,
    init_db,
    update_book,
)

st.set_page_config(
    page_title="도서 관리 시스템 | Book Management System",
    page_icon="📘",
    layout="wide",
    initial_sidebar_state="expanded",
)


def apply_blue_white_theme() -> None:
    """Apply a clean blue-and-white dashboard theme via custom CSS."""
    st.markdown(
        """
        <style>
        .stApp {
            background-color: #F8FAFC;
            color: #0F172A;
        }
        [data-testid="stSidebar"] {
            background: linear-gradient(180deg, #EFF6FF 0%, #FFFFFF 100%);
            border-right: 1px solid #DBEAFE;
        }
        .hero-header {
            background: linear-gradient(135deg, #1E3A8A 0%, #2563EB 100%);
            color: #FFFFFF;
            padding: 1.4rem 1.8rem;
            border-radius: 14px;
            margin-bottom: 1.25rem;
            box-shadow: 0 6px 20px rgba(37, 99, 235, 0.16);
        }
        .hero-header h1 {
            margin: 0;
            font-size: 1.65rem;
            font-weight: 700;
            color: #FFFFFF;
        }
        .hero-header p {
            margin: 0.35rem 0 0 0;
            font-size: 0.95rem;
            color: #DBEAFE;
        }
        .stat-card {
            background-color: #FFFFFF;
            border: 1px solid #DBEAFE;
            border-top: 4px solid #2563EB;
            border-radius: 12px;
            padding: 1rem 1.2rem;
            box-shadow: 0 2px 10px rgba(15, 23, 42, 0.04);
        }
        .stat-label {
            font-size: 0.85rem;
            font-weight: 600;
            color: #475569;
            margin-bottom: 0.3rem;
        }
        .stat-value {
            font-size: 1.75rem;
            font-weight: 700;
            color: #1E40AF;
            line-height: 1.2;
        }
        .section-card {
            background-color: #FFFFFF;
            border: 1px solid #DBEAFE;
            border-radius: 12px;
            padding: 1.25rem 1.4rem;
            margin-bottom: 1rem;
            box-shadow: 0 2px 8px rgba(15, 23, 42, 0.03);
        }
        .section-title {
            color: #1E3A8A;
            font-size: 1.15rem;
            font-weight: 700;
            margin-bottom: 0.75rem;
        }
        .danger-box {
            background-color: #FEF2F2;
            border: 1px solid #FECACA;
            border-left: 4px solid #DC2626;
            border-radius: 10px;
            padding: 1rem 1.2rem;
            margin: 0.8rem 0;
        }
        div.stButton > button[kind="primary"] {
            background-color: #2563EB;
            border-color: #2563EB;
            color: #FFFFFF;
            border-radius: 8px;
            font-weight: 600;
        }
        div.stButton > button[kind="primary"]:hover {
            background-color: #1D4ED8;
            border-color: #1D4ED8;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_header() -> None:
    """Render top blue-and-white banner."""
    st.markdown(
        """
        <div class="hero-header">
            <h1>도서 관리 시스템 (Book Management System)</h1>
            <p>Python · Streamlit · Turso(SQLite 호환 클라우드 DB) 기반 3NF 도서 관리 대시보드</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_setup_guide(error_message: str) -> None:
    """Display clear Turso configuration instructions when credentials are missing."""
    st.error(error_message)
    st.markdown(
        """
        <div class="section-card">
            <div class="section-title">Turso 클라우드 데이터베이스 연결 설정 안내</div>
            <p>이 애플리케이션은 <code>turso_serverless</code>를 통해 Turso 원격 DB에 연결합니다. 보안을 위해 접속 정보는 코드에 직접 입력하지 않으며, 아래 두 가지 방법 중 하나로 설정해야 합니다.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.markdown("#### 방법 1. Streamlit Secrets 사용 (로컬 및 Streamlit Community Cloud 권장)")
    st.code(
        'TURSO_DATABASE_URL = "libsql://<your-db-name>-<your-org>.turso.io"\n'
        'TURSO_AUTH_TOKEN = "<your-turso-auth-token>"',
        language="toml",
    )
    st.caption("로컬에서는 프로젝트 루트의 `.streamlit/secrets.toml` 파일에 저장하고, 배포 시에는 Streamlit Cloud App Settings > Secrets에 입력하세요.")

    st.markdown("#### 방법 2. 시스템 환경변수 사용")
    st.code(
        'set TURSO_DATABASE_URL=libsql://<your-db-name>-<your-org>.turso.io\n'
        'set TURSO_AUTH_TOKEN=<your-turso-auth-token>',
        language="bat",
    )


def render_statistics(stats: Dict[str, int]) -> None:
    """Render 4 KPI summary cards at the top of the dashboard."""
    col1, col2, col3, col4 = st.columns(4)
    cards = [
        (col1, "전체 도서 종수", f"{stats['total_books']:,}종"),
        (col2, "총 보유 권수", f"{stats['total_copies']:,}권"),
        (col3, "등록 저자 수", f"{stats['total_authors']:,}명"),
        (col4, "카테고리 수", f"{stats['total_categories']:,}개"),
    ]
    for col, label, value in cards:
        with col:
            st.markdown(
                f"""
                <div class="stat-card">
                    <div class="stat-label">{label}</div>
                    <div class="stat-value">{value}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
    st.markdown("<div style='height: 1rem;'></div>", unsafe_allow_html=True)


def render_search_page() -> None:
    """Render the book listing and search page."""
    st.subheader("도서 조회 및 검색")

    categories = get_all_categories()
    category_options = {"전체 카테고리": None}
    for cat in categories:
        category_options[cat["category_name"]] = cat["category_id"]

    with st.container():
        c1, c2, c3 = st.columns([1.2, 2.6, 1.4])
        with c1:
            search_field = st.selectbox(
                "검색 대상",
                options=["전체", "도서명", "저자명", "출판사"],
                index=0,
            )
        with c2:
            search_query = st.text_input(
                "검색어",
                placeholder="도서명, 저자명 또는 출판사를 입력하세요...",
            )
        with c3:
            selected_category_label = st.selectbox(
                "카테고리 필터",
                options=list(category_options.keys()),
                index=0,
            )

    selected_category_id = category_options[selected_category_label]
    books = get_all_books(
        search_query=search_query,
        search_field=search_field,
        category_id=selected_category_id,
    )

    st.info(f"검색 결과: 총 **{len(books)}건**의 도서가 조회되었습니다.")

    if not books:
        st.warning("조건에 일치하는 도서가 없습니다. 검색어나 카테고리 필터를 변경해 보세요.")
        return

    df = pd.DataFrame(books)
    display_df = df[
        [
            "book_id",
            "title",
            "author_name",
            "category_name",
            "publisher",
            "publish_year",
            "isbn",
            "quantity",
            "created_at",
        ]
    ].rename(
        columns={
            "book_id": "도서ID",
            "title": "도서명",
            "author_name": "저자명",
            "category_name": "카테고리",
            "publisher": "출판사",
            "publish_year": "출판연도",
            "isbn": "ISBN",
            "quantity": "수량",
            "created_at": "등록일시",
        }
    )

    st.dataframe(display_df, use_container_width=True, hide_index=True)


def render_quick_master_data_adders() -> None:
    """Allow adding a new author or category directly from registration/edit screens."""
    with st.expander("새 저자 또는 새 카테고리 추가하기", expanded=False):
        col_a, col_c = st.columns(2)
        with col_a:
            with st.form("quick_add_author_form", clear_on_submit=True):
                st.markdown("**새 저자 등록**")
                new_author_name = st.text_input("저자명 *", max_chars=100)
                new_author_bio = st.text_area("저자 소개", max_chars=500, height=80)
                submitted_author = st.form_submit_button("저자 추가", type="primary")
                if submitted_author:
                    try:
                        add_author(new_author_name, new_author_bio)
                        st.success(f"저자 '{new_author_name.strip()}'이(가) 등록되었습니다.")
                        st.rerun()
                    except (ValidationError, DatabaseIntegrityError) as exc:
                        st.error(str(exc))

        with col_c:
            with st.form("quick_add_category_form", clear_on_submit=True):
                st.markdown("**새 카테고리 등록**")
                new_category_name = st.text_input("카테고리명 *", max_chars=60)
                submitted_category = st.form_submit_button("카테고리 추가", type="primary")
                if submitted_category:
                    try:
                        add_category(new_category_name)
                        st.success(f"카테고리 '{new_category_name.strip()}'이(가) 등록되었습니다.")
                        st.rerun()
                    except (ValidationError, DatabaseIntegrityError) as exc:
                        st.error(str(exc))


def render_create_page() -> None:
    """Render the new book registration page."""
    st.subheader("도서 등록")
    render_quick_master_data_adders()

    authors = get_all_authors()
    categories = get_all_categories()

    if not authors or not categories:
        st.warning("도서를 등록하려면 먼저 저자와 카테고리가 1건 이상 존재해야 합니다.")
        return

    author_options = {
        f"{a['author_name']} (ID: {a['author_id']})": a["author_id"] for a in authors
    }
    category_options = {c["category_name"]: c["category_id"] for c in categories}
    current_year = datetime.now().year

    with st.form("create_book_form", clear_on_submit=False):
        col1, col2 = st.columns(2)
        with col1:
            title = st.text_input("도서명 *", placeholder="예: 데이터베이스 시스템")
            selected_author = st.selectbox("저자 *", options=list(author_options.keys()))
            publisher = st.text_input("출판사 *", placeholder="예: 한빛아카데미")
        with col2:
            selected_category = st.selectbox("카테고리 *", options=list(category_options.keys()))
            publish_year = st.number_input(
                "출판연도 *",
                min_value=1450,
                max_value=current_year + 1,
                value=current_year,
                step=1,
            )
            isbn = st.text_input("ISBN (10자리 또는 13자리) *", placeholder="예: 9788966260959")
            quantity = st.number_input("보유 수량 *", min_value=0, max_value=100000, value=1, step=1)

        submitted = st.form_submit_button("도서 등록하기", type="primary")
        if submitted:
            try:
                new_id = add_book(
                    title=title,
                    author_id=author_options[selected_author],
                    category_id=category_options[selected_category],
                    publisher=publisher,
                    publish_year=publish_year,
                    isbn=isbn,
                    quantity=quantity,
                )
                st.success(f"도서 '{title.strip()}' (ID: {new_id})가 성공적으로 등록되었습니다.")
            except (ValidationError, DatabaseIntegrityError) as exc:
                st.error(str(exc))
            except Exception as exc:
                st.error(f"도서 등록 중 예기치 않은 오류가 발생했습니다: {exc}")


def render_update_page() -> None:
    """Render the book edit page."""
    st.subheader("도서 수정")

    books = get_all_books()
    if not books:
        st.info("수정할 수 있는 도서가 없습니다. 먼저 도서를 등록해 주세요.")
        return

    book_labels = {
        f"[{b['book_id']}] {b['title']} - {b['author_name']} (ISBN: {b['isbn']})": b["book_id"]
        for b in books
    }
    selected_label = st.selectbox("수정할 도서 선택", options=list(book_labels.keys()))
    selected_book_id = book_labels[selected_label]

    book = get_book_by_id(selected_book_id)
    if not book:
        st.error("선택한 도서 정보를 불러오지 못했습니다.")
        return

    authors = get_all_authors()
    categories = get_all_categories()
    author_options = {
        f"{a['author_name']} (ID: {a['author_id']})": a["author_id"] for a in authors
    }
    category_options = {c["category_name"]: c["category_id"] for c in categories}

    author_keys = list(author_options.keys())
    author_values = list(author_options.values())
    default_author_idx = (
        author_values.index(book["author_id"]) if book["author_id"] in author_values else 0
    )

    category_keys = list(category_options.keys())
    category_values = list(category_options.values())
    default_category_idx = (
        category_values.index(book["category_id"]) if book["category_id"] in category_values else 0
    )

    current_year = datetime.now().year
    with st.form(key=f"update_book_form_{selected_book_id}"):
        col1, col2 = st.columns(2)
        with col1:
            title = st.text_input("도서명 *", value=book["title"])
            selected_author = st.selectbox(
                "저자 *",
                options=author_keys,
                index=default_author_idx,
            )
            publisher = st.text_input("출판사 *", value=book["publisher"])
        with col2:
            selected_category = st.selectbox(
                "카테고리 *",
                options=category_keys,
                index=default_category_idx,
            )
            publish_year = st.number_input(
                "출판연도 *",
                min_value=1450,
                max_value=current_year + 1,
                value=int(book["publish_year"]),
                step=1,
            )
            isbn = st.text_input("ISBN *", value=book["isbn"])
            quantity = st.number_input(
                "보유 수량 *",
                min_value=0,
                max_value=100000,
                value=int(book["quantity"]),
                step=1,
            )

        submitted = st.form_submit_button("수정 내용 저장", type="primary")
        if submitted:
            try:
                update_book(
                    book_id=selected_book_id,
                    title=title,
                    author_id=author_options[selected_author],
                    category_id=category_options[selected_category],
                    publisher=publisher,
                    publish_year=publish_year,
                    isbn=isbn,
                    quantity=quantity,
                )
                st.success(f"도서 ID {selected_book_id} ('{title.strip()}') 정보가 수정되었습니다.")
            except (ValidationError, DatabaseIntegrityError) as exc:
                st.error(str(exc))
            except Exception as exc:
                st.error(f"도서 수정 중 예기치 않은 오류가 발생했습니다: {exc}")


def render_delete_page() -> None:
    """Render the book deletion page with explicit confirmation."""
    st.subheader("도서 삭제")

    books = get_all_books()
    if not books:
        st.info("삭제할 수 있는 도서가 없습니다.")
        return

    book_labels = {
        f"[{b['book_id']}] {b['title']} - {b['author_name']} (ISBN: {b['isbn']})": b["book_id"]
        for b in books
    }
    selected_label = st.selectbox("삭제할 도서 선택", options=list(book_labels.keys()))
    selected_book_id = book_labels[selected_label]

    book = get_book_by_id(selected_book_id)
    if not book:
        st.error("선택한 도서 정보를 찾을 수 없습니다.")
        return

    st.markdown(
        f"""
        <div class="danger-box">
            <strong>삭제 대상 도서 정보</strong><br/>
            • <b>도서 ID:</b> {book['book_id']}<br/>
            • <b>도서명:</b> {book['title']}<br/>
            • <b>저자:</b> {book['author_name']}<br/>
            • <b>카테고리:</b> {book['category_name']}<br/>
            • <b>출판사 / 출판연도:</b> {book['publisher']} / {book['publish_year']}<br/>
            • <b>ISBN:</b> {book['isbn']}<br/>
            • <b>보유 수량:</b> {book['quantity']}권
        </div>
        """,
        unsafe_allow_html=True,
    )

    confirmed = st.checkbox(
        "위 도서 정보를 확인했으며, 영구 삭제에 동의합니다.",
        key=f"confirm_delete_{selected_book_id}",
    )

    if st.button("선택한 도서 삭제", type="primary"):
        if not confirmed:
            st.warning("삭제를 진행하려면 먼저 삭제 확인 체크박스를 선택해 주세요.")
            return
        try:
            deleted = delete_book(selected_book_id)
            st.success(
                f"도서 '{deleted['title']}' (저자: {deleted['author_name']}, ISBN: {deleted['isbn']})이(가) 삭제되었습니다."
            )
            st.rerun()
        except (ValidationError, DatabaseIntegrityError) as exc:
            st.error(str(exc))
        except Exception as exc:
            st.error(f"도서 삭제 중 예기치 않은 오류가 발생했습니다: {exc}")


def main() -> None:
    """Main Streamlit entrypoint."""
    apply_blue_white_theme()
    render_header()

    with st.sidebar:
        st.markdown("### 메뉴")
        menu = st.radio(
            "기능 선택",
            options=["도서 조회", "도서 등록", "도서 수정", "도서 삭제"],
            label_visibility="collapsed",
        )
        st.divider()
        st.markdown("### 데이터베이스 상태")
        if st.button("DB 초기화 및 샘플 확인", use_container_width=True):
            st.session_state["db_initialized"] = False
            st.rerun()

    if not st.session_state.get("db_initialized", False):
        try:
            init_db(seed_samples=True)
            st.session_state["db_initialized"] = True
        except DatabaseConfigError as exc:
            render_setup_guide(str(exc))
            return
        except Exception as exc:
            st.error(f"데이터베이스 연결 또는 초기화 중 오류가 발생했습니다: {exc}")
            return

    try:
        stats = get_statistics()
    except DatabaseConfigError as exc:
        render_setup_guide(str(exc))
        return
    except Exception as exc:
        st.error(f"통계 조회 중 오류가 발생했습니다: {exc}")
        return

    with st.sidebar:
        st.success("Turso 원격 DB 연결됨")
        st.caption(
            f"도서 {stats['total_books']}종 · 저자 {stats['total_authors']}명 · 카테고리 {stats['total_categories']}개"
        )

    render_statistics(stats)

    if menu == "도서 조회":
        render_search_page()
    elif menu == "도서 등록":
        render_create_page()
    elif menu == "도서 수정":
        render_update_page()
    elif menu == "도서 삭제":
        render_delete_page()


if __name__ == "__main__":
    main()
