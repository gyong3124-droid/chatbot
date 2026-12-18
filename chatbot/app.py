import json
import os
from datetime import datetime

import requests
import streamlit as st
from streamlit.errors import StreamlitSecretNotFoundError


OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
DEFAULT_MODEL = "openrouter/free"


def get_secret(key, default=""):
    try:
        return st.secrets[key]
    except (KeyError, FileNotFoundError, StreamlitSecretNotFoundError):
        return os.getenv(key, default)


def get_api_key():
    api_key = get_secret("OPENROUTER_API_KEY")
    if not api_key:
        st.error(
            "OPENROUTER_API_KEY가 설정되지 않았습니다. "
            "Streamlit Cloud의 Secrets에 API 키를 추가해주세요."
        )
        st.stop()
    return api_key


def request_openrouter(messages, api_key, model):
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    referer = get_secret("OPENROUTER_SITE_URL")
    title = get_secret("OPENROUTER_APP_NAME", "Student Counseling Bot")
    if referer and referer.isascii():
        headers["HTTP-Referer"] = referer
    if title and title.isascii():
        headers["X-Title"] = title

    payload = {
        "model": model,
        "messages": messages,
        "stream": False,
    }
    try:
        response = requests.post(
            OPENROUTER_URL,
            headers=headers,
            json=payload,
            timeout=(10, 180),
        )
    except requests.exceptions.RequestException as error:
        raise RuntimeError(
            "OpenRouter에 연결하지 못했습니다. 네트워크를 확인해주세요."
        ) from error

    try:
        try:
            data = response.json()
        except ValueError as error:
            raise RuntimeError(
                f"OpenRouter가 JSON이 아닌 응답을 보냈습니다. "
                f"(HTTP {response.status_code})"
            ) from error

        if not isinstance(data, dict):
            raise RuntimeError("OpenRouter가 예상하지 못한 응답을 보냈습니다.")

        api_error = data.get("error")
        if api_error:
            if isinstance(api_error, dict):
                message = api_error.get("message", "요청 실패")
            else:
                message = str(api_error)
            raise RuntimeError(
                f"OpenRouter 오류 (HTTP {response.status_code}): {message}"
            )

        if not response.ok:
            raise RuntimeError(
                f"OpenRouter 요청에 실패했습니다. (HTTP {response.status_code})"
            )

        choices = data.get("choices")
        if (
            not isinstance(choices, list)
            or not choices
            or not isinstance(choices[0], dict)
        ):
            raise RuntimeError(
                "OpenRouter가 답변을 반환하지 않았습니다. "
                "다른 모델로 다시 시도해주세요."
            )

        choice = choices[0]
        choice_error = choice.get("error")
        if choice_error or choice.get("finish_reason") == "error":
            if isinstance(choice_error, dict):
                message = choice_error.get("message", "모델 응답 오류")
            else:
                message = (
                    str(choice_error) if choice_error else "모델 응답 오류"
                )
            raise RuntimeError(f"OpenRouter 모델 오류: {message}")

        message = choice.get("message")
        content = message.get("content") if isinstance(message, dict) else None
        if not isinstance(content, str) or not content.strip():
            raise RuntimeError(
                "OpenRouter가 빈 답변을 반환했습니다. "
                "다른 모델로 다시 시도해주세요."
            )
    finally:
        response.close()

    yield content


def profile_text(profile):
    fields = [
        ("학교", profile["school"]),
        ("고유 학번", profile["student_id"]),
        ("희망 학과", profile["major"]),
        ("강점 과목", profile["strength"]),
        ("세특/동아리 키워드", profile["activity"]),
        ("현재 고민", profile["concern"]),
    ]
    return "\n".join(f"- {label}: {value or '미입력'}" for label, value in fields)


def initialize_session():
    if "profile" not in st.session_state:
        st.session_state.profile = {
            "school": "",
            "student_id": "",
            "major": "",
            "strength": "",
            "activity": "",
            "concern": "",
        }
    if "saved_profiles" not in st.session_state:
        st.session_state.saved_profiles = {}
    if "messages" not in st.session_state:
        st.session_state.messages = []


def save_profile(profile):
    school = profile["school"].strip()
    student_id = profile["student_id"].strip()
    if not school or not student_id:
        st.warning("학교와 고유 학번을 입력해주세요.")
        return

    st.session_state.profile = profile
    st.session_state.saved_profiles[f"{school}\u0000{student_id}"] = profile
    st.success("현재 세션에 프로필을 저장했습니다.")


def load_profile(school, student_id):
    key = f"{school.strip()}\u0000{student_id.strip()}"
    profile = st.session_state.saved_profiles.get(key)
    if profile is None:
        st.warning("현재 세션에 저장된 프로필이 없습니다.")
        return
    st.session_state.profile = profile
    st.rerun()


def render_profile():
    st.subheader("학생 프로필")
    profile = st.session_state.profile

    with st.form("profile_form"):
        school = st.text_input("학교", value=profile["school"])
        student_id = st.text_input("고유 학번", value=profile["student_id"])
        major = st.text_input("희망 학과", value=profile["major"])
        strength = st.text_input("강점 과목", value=profile["strength"])
        activity = st.text_area(
            "세특/동아리 키워드",
            value=profile["activity"],
            height=90,
        )
        concern = st.text_area("현재 고민", value=profile["concern"], height=90)
        saved = st.form_submit_button("프로필 저장")

    if saved:
        save_profile(
            {
                "school": school,
                "student_id": student_id,
                "major": major,
                "strength": strength,
                "activity": activity,
                "concern": concern,
            }
        )

    with st.expander("학교·학번으로 불러오기"):
        load_school = st.text_input("불러올 학교", key="load_school")
        load_student_id = st.text_input("불러올 학번", key="load_student_id")
        if st.button("프로필 불러오기"):
            load_profile(load_school, load_student_id)

    profile_json = json.dumps(
        st.session_state.profile, ensure_ascii=False, indent=2
    )
    st.download_button(
        "프로필 JSON 다운로드",
        profile_json,
        file_name="student_profile.json",
        mime="application/json",
    )


def render_history_download():
    history = "\n\n".join(
        f"[{item.get('time', '')}]\n"
        f"{'질문' if item['role'] == 'user' else '답변'}: {item['content']}"
        for item in st.session_state.messages
    )
    st.download_button(
        "상담 기록 텍스트 다운로드",
        history,
        file_name="counsel_history.txt",
        mime="text/plain",
    )


def send_question(question, api_key, model):
    st.session_state.messages.append(
        {
            "role": "user",
            "content": question,
            "time": datetime.now().astimezone().isoformat(),
        }
    )
    with st.chat_message("user"):
        st.markdown(question)

    system_prompt = (
        "너는 학생 진로 상담을 돕는 친절한 상담 봇이다. "
        "학생의 프로필을 참고해 구체적이고 현실적인 답변을 한국어로 제공한다.\n\n"
        f"{profile_text(st.session_state.profile)}"
    )
    api_messages = [
        {"role": "system", "content": system_prompt},
        *(
            {"role": item["role"], "content": item["content"]}
            for item in st.session_state.messages
        ),
    ]

    with st.chat_message("assistant"):
        try:
            answer = st.write_stream(
                request_openrouter(api_messages, api_key, model)
            )
        except requests.exceptions.HTTPError as error:
            status = error.response.status_code if error.response else "unknown"
            st.error(f"OpenRouter 요청이 실패했습니다. (HTTP {status})")
            return
        except requests.exceptions.RequestException:
            st.error("OpenRouter 서버에 연결하지 못했습니다.")
            return
        except RuntimeError as error:
            st.error(str(error))
            return

    if answer:
        st.session_state.messages.append(
            {
                "role": "assistant",
                "content": answer,
                "time": datetime.now().astimezone().isoformat(),
            }
        )


def main():
    st.set_page_config(page_title="학생 진로 상담 봇", page_icon="🎓")
    st.title("🎓 학생 진로 상담 봇")
    st.caption("OpenRouter 무료 API를 사용하는 Streamlit 챗봇")

    initialize_session()
    api_key = get_api_key()
    model = get_secret("OPENROUTER_MODEL", DEFAULT_MODEL)

    left, right = st.columns([1, 2], gap="large")
    with left:
        render_profile()
        render_history_download()

    with right:
        st.subheader("진로 상담")
        for message in st.session_state.messages:
            with st.chat_message(message["role"]):
                st.markdown(message["content"])

        quick_columns = st.columns(3)
        quick_prompts = [
            ("세특 추천", "내 프로필을 바탕으로 세특에 넣을 활동과 표현을 추천해줘."),
            ("면접 질문", "내 프로필을 바탕으로 면접 질문 5개와 모범 답변을 만들어줘."),
            ("독서 추천", "내 관심 분야와 현재 고민에 맞는 독서 책 5권을 추천해줘."),
        ]
        for column, (label, prompt) in zip(quick_columns, quick_prompts):
            if column.button(label, use_container_width=True):
                send_question(prompt, api_key, model)

        question = st.chat_input("질문을 입력하세요")
        if question:
            send_question(question, api_key, model)


if __name__ == "__main__":
    main()
