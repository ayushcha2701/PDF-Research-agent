import requests
import streamlit as st

API_URL = "http://127.0.0.1:8000/chat"

st.title("PDF Research Copilot")

if "messages" not in st.session_state:
    st.session_state.messages = []

def show_warning(unsupported: list[str]):
    if unsupported:
        st.warning("These citations were not in the search results, so check them: " + ", ".join(unsupported))


for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        show_warning(message.get("unsupported", []))


def ask_api(question: str) -> tuple[str, list[str]]:
    """Send the question to the API. Returns (text to show, unsupported citations)."""
    try:
        response = requests.post(API_URL, json={"message": question}, timeout=120)
    except requests.exceptions.ConnectionError:
        return "Error: cannot reach the API. Is it running on " + API_URL + "?", []
    except requests.exceptions.Timeout:
        return "Error: the API took too long to answer.", []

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