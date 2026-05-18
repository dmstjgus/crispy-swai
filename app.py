import streamlit as st
import pandas as pd
import os
from copy import deepcopy

# ---------------------------------------------------
# 기본 설정
# ---------------------------------------------------

st.set_page_config(page_title="OptiSchedule AI", layout="wide")

subjects_df = pd.read_csv("subjects.csv", encoding="utf-8-sig")

if not os.path.exists("users.csv"):
    pd.DataFrame(columns=["id", "password"]).to_csv("users.csv", index=False)

users_df = pd.read_csv("users.csv")

# ---------------------------------------------------
# 세션 상태
# ---------------------------------------------------

if "logged_in" not in st.session_state:
    st.session_state.logged_in = False

if "user" not in st.session_state:
    st.session_state.user = ""

if "schedule" not in st.session_state:
    st.session_state.schedule = []

if "results" not in st.session_state:
    st.session_state.results = []

# 🔥 기록 저장 리스트 추가
if "history" not in st.session_state:
    st.session_state.history = []

if "page" not in st.session_state:
    st.session_state.page = "login"

# ---------------------------------------------------
# 충돌 검사 (점심 규칙 포함)
# ---------------------------------------------------

def conflict(a, b):

    # 같은 요일이 아니면 충돌 없음
    if a["요일"] != b["요일"]:
        return False

    # 기본 시간 겹침 체크
    if a["시작"] <= b["끝"] and b["시작"] <= a["끝"]:
        return True

    return False

# ---------------------------------------------------
# 점수 함수
# ---------------------------------------------------

def score(schedule):

    s = 100
    days = {}

    for i in range(len(schedule) - 1):
        d = abs(schedule[i]["x"] - schedule[i+1]["x"]) + abs(schedule[i]["y"] - schedule[i+1]["y"])
        s -= d * 8

    for c in schedule:

        # 오전 수업 패널티
        if c["시작"] <= 4:
            s -= 3

        # 🔥 4~5교시 포함 수업 강력 패널티
        if c["시작"] <= 4 and c["끝"] >= 5:
            s -= 50   # 핵심

        days[c["요일"]] = days.get(c["요일"], 0) + 1

    s -= max(days.values()) * 2

    return s

# ---------------------------------------------------
# 추천 이유
# ---------------------------------------------------

def explain(schedule):

    out = []

    for c in schedule:
        text = f"{c['과목명']} → "

        if c["시작"] <= 4:
            text += "오전 부담 낮음, "

        text += f"교실 ({c['x']},{c['y']}) 고려"
        out.append(text)

    return out

# ---------------------------------------------------
# 백트래킹
# ---------------------------------------------------

def backtracking(subjects, idx, current, results):

    if idx == len(subjects):
        s = score(current)
        results.append((s, deepcopy(current)))
        return

    subject = subjects[idx]

    classes = subjects_df[subjects_df["과목명"] == subject].head(3)

    for _, row in classes.iterrows():

        cls = row.to_dict()

        if any(conflict(cls, c) for c in current):
            continue

        current.append(cls)
        backtracking(subjects, idx + 1, current, results)
        current.pop()

# ---------------------------------------------------
# Top-K 생성
# ---------------------------------------------------

def generate(subjects):

    results = []
    backtracking(subjects, 0, [], results)

    results.sort(key=lambda x: x[0], reverse=True)

    return results[:3]

# ---------------------------------------------------
# 시간표 UI
# ---------------------------------------------------

def render_timetable(schedule):

    days = ["월", "화", "수", "목", "금"]
    grid = {d: [""] * 7 for d in days}

    for c in schedule:
        for p in range(c["시작"], c["끝"] + 1):
            grid[c["요일"]][p - 1] = c["과목명"]

    html = """
    <style>
        .table {
            border-collapse: collapse;
            width: 100%;
            text-align: center;
        }
        .table th, .table td {
            border: 1px solid #ddd;
            padding: 10px;
            height: 50px;
        }
        .table th {
            background-color: #2563eb;
            color: white;
        }
        .cell {
            background-color: #e0f2fe;
            font-weight: bold;
        }
    </style>

    <table class="table">
        <tr>
            <th>교시</th>
            <th>월</th>
            <th>화</th>
            <th>수</th>
            <th>목</th>
            <th>금</th>
        </tr>
    """

    for i in range(7):
        html += f"<tr><td>{i+1}</td>"

        for d in days:
            val = grid[d][i]
            if val:
                html += f"<td class='cell'>{val}</td>"
            else:
                html += "<td></td>"

        html += "</tr>"

    html += "</table>"

    st.markdown(html, unsafe_allow_html=True)

# ---------------------------------------------------
# 로그인
# ---------------------------------------------------

def login_page():

    st.title("OptiSchedule Login")

    uid = st.text_input("ID")
    pw = st.text_input("Password", type="password")

    if st.button("로그인"):

        user = users_df[(users_df["id"] == uid) & (users_df["password"] == pw)]

        if not user.empty:
            st.session_state.logged_in = True
            st.session_state.user = uid
            st.rerun()
        else:
            st.error("로그인 실패")

    if st.button("회원가입"):
        st.session_state.page = "signup"
        st.rerun()

# ---------------------------------------------------
# 회원가입
# ---------------------------------------------------

def signup_page():

    st.title("회원가입")

    nid = st.text_input("아이디")
    npw = st.text_input("비밀번호", type="password")

    if st.button("가입 완료"):

        if nid in users_df["id"].values:
            st.error("이미 존재하는 아이디입니다.")
        else:
            new_user = pd.DataFrame([{"id": nid, "password": npw}])
            new_user.to_csv("users.csv", mode="a", header=False, index=False)

            st.success("회원가입 완료!")
            st.session_state.page = "login"
            st.rerun()

# ---------------------------------------------------
# 메인
# ---------------------------------------------------

def main():

    st.title("OptiSchedule AI")

    st.write(f"👤 {st.session_state.user}")

    req = subjects_df[subjects_df["분류"] == "필수"]["과목명"].unique()
    opt = subjects_df[subjects_df["분류"] == "선택"]["과목명"].unique()

    r = st.multiselect("필수 과목", req)
    o = st.multiselect("선택 과목", opt)

    if st.button("시간표 생성"):

        st.session_state.results = generate(r + o)

    # ---------------------------------------------------
    # 추천 결과
    # ---------------------------------------------------

    if st.session_state.results:

        for i, (sc, sch) in enumerate(st.session_state.results):

            st.subheader(f"추천 {i+1} (점수: {sc})")

            render_timetable(sch)

            st.markdown("### 추천 이유")
            for x in explain(sch):
                st.write("•", x)

            if st.button(f"선택 {i+1}", key=f"sel{i}"):

                st.session_state.schedule = sch

                # 🔥 기록 저장 추가
                st.session_state.history.append(sch)

                st.success("선택 완료")
                st.rerun()

    # ---------------------------------------------------
    # 최종 시간표
    # ---------------------------------------------------

    if st.session_state.schedule:

        st.subheader("📌 최종 시간표")
        render_timetable(st.session_state.schedule)

    # ---------------------------------------------------
    # 🔥 기록 보기 기능
    # ---------------------------------------------------

    st.divider()
    st.subheader("📂 시간표 기록")

    if st.button("기록 보기"):

        if len(st.session_state.history) == 0:
            st.info("저장된 기록이 없습니다.")
        else:
            for i, h in enumerate(st.session_state.history):

                st.write(f"### 기록 {i+1}")
                render_timetable(h)

# ---------------------------------------------------
# 실행
# ---------------------------------------------------

if not st.session_state.logged_in:

    if st.session_state.page == "signup":
        signup_page()
    else:
        login_page()

else:
    main()