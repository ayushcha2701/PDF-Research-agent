import requests
import streamlit as st

BASE_URL = "http://127.0.0.1:8000"
API_URL = BASE_URL + "/chat"

st.title("PDF Research Copilot")

if "messages" not in st.session_state:
    st.session_state.messages = []

# token stays None until a login succeeds; None means "not logged in"
if "token" not in st.session_state:
    st.session_state.token = None
    st.session_state.username = None

def show_warning(unsupported: list[str]):
    if unsupported:
        st.warning("These citations were not in the search results, so check them: " + ", ".join(unsupported))


def error_detail(response) -> str:
    try:
        return response.json().get("detail", "something went wrong")
    except ValueError:
        return "something went wrong"


def sign_up(username: str, password: str) -> str | None:
    """Create an account. Returns an error message, or None on success."""
    try:
        response = requests.post(BASE_URL + "/register",
                                 json={"username": username, "password": password}, timeout=30)
    except requests.exceptions.RequestException:
        return "Error: cannot reach the API."
    return None if response.ok else error_detail(response)


def log_in(username: str, password: str) -> str | None:
    """Log in and keep the token. Returns an error message, or None on success."""
    try:
        # the login endpoint reads a form, so this is data=, not json=
        response = requests.post(BASE_URL + "/login",
                                 data={"username": username, "password": password}, timeout=30)
    except requests.exceptions.RequestException:
        return "Error: cannot reach the API."
    if not response.ok:
        return error_detail(response)
    st.session_state.token = response.json()["access_token"]
    st.session_state.username = username.strip().lower()
    return None


# the lock: without a token only the login and sign-up forms are shown
if st.session_state.token is None:
    login_tab, signup_tab = st.tabs(["Log in", "Sign up"])

    with login_tab:
        with st.form("login"):
            username = st.text_input("Username")
            password = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Log in")
        if submitted:
            error = log_in(username, password)
            if error:
                st.error(error)
            else:
                st.rerun()

    with signup_tab:
        with st.form("signup"):
            new_username = st.text_input("Choose a username")
            new_password = st.text_input("Choose a password (8+ characters)", type="password")
            created = st.form_submit_button("Sign up")
        if created:
            error = sign_up(new_username, new_password)
            if error:
                st.error(error)
            else:
                st.success("Account created. Now log in.")

    st.stop()

st.sidebar.write(f"Logged in as **{st.session_state.username}**")
if st.sidebar.button("Log out"):
    st.session_state.token = None
    st.session_state.username = None
    st.session_state.messages = []
    st.rerun()


for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        show_warning(message.get("unsupported", []))


def ask_api(question: str) -> tuple[str, list[str]]:
    """Send the question to the API. Returns (text to show, unsupported citations)."""
    try:
        response = requests.post(API_URL, json={"message": question},
                                 headers={"Authorization": "Bearer " + st.session_state.token},
                                 timeout=120)
    except requests.exceptions.ConnectionError:
        return "Error: cannot reach the API. Is it running on " + API_URL + "?", []
    except requests.exceptions.Timeout:
        return "Error: the API took too long to answer.", []

    if response.status_code == 401:
        # the token expired (they last 60 minutes): the next screen refresh shows the login again
        st.session_state.token = None
        return "Your session expired. Please log in again.", []

    if response.ok:
        data = response.json()
        return data["answer"], data.get("unsupported_citations", [])

    try:
        detail = response.json().get("detail", "something went wrong")
    except ValueError:
        detail = "something went wrong"
    return f"Error: {detail}", []


question = st.chat_input("Ask about your documents")

if question:
    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)

    with st.chat_message("assistant"):
        with st.spinner("Searching the documents..."):
            answer, unsupported = ask_api(question)
        st.markdown(answer)
        show_warning(unsupported)

    st.session_state.messages.append({"role": "assistant", "content": answer, "unsupported": unsupported})