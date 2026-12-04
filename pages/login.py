import streamlit as st

from portal_auth import authenticate_user, init_db, register_user, start_session

init_db()

st.title("Pricing Intelligence Portal")
st.caption("Product Pricing & Competitor Analysis")
st.write(
    "Sign in to explore product pricing, competitor comparisons and analytics."
)
st.divider()

mode = st.radio(
    "Choose an option",
    ["Login", "Create Account"],
    horizontal=True,
    label_visibility="collapsed",
)

if mode == "Login":
    with st.form("login_form"):
        st.subheader("Welcome back")
        username = st.text_input("Username", max_chars=32)
        password = st.text_input("Password", type="password", max_chars=128)
        submitted = st.form_submit_button("Login", use_container_width=True)

    if submitted:
        if not username.strip() or not password:
            st.error("Enter both your username and password.")
        else:
            user = authenticate_user(username, password)
            if user:
                st.session_state["user_id"] = user["id"]
                st.session_state["username"] = user["username"]
                st.session_state["session_id"] = start_session(user["id"])
                st.success("Login successful.")
                st.rerun()
            else:
                st.error("Incorrect username or password.")

else:
    with st.form("signup_form"):
        st.subheader("Create your account")
        username = st.text_input(
            "Choose a username",
            max_chars=32,
            help="Use 3–32 letters, numbers, dots, underscores or hyphens.",
        )
        email = st.text_input("Email address", max_chars=254)
        password = st.text_input(
            "Create password",
            type="password",
            max_chars=128,
            help="Use at least 8 characters.",
        )
        confirm = st.text_input("Confirm password", type="password", max_chars=128)
        submitted = st.form_submit_button("Create Account", use_container_width=True)

    if submitted:
        if password != confirm:
            st.error("The passwords do not match.")
        else:
            success, message = register_user(username, email, password)
            if success:
                st.success(message)
                st.info("Switch to Login to access your account.")
            else:
                st.error(message)

st.divider()
st.caption(
    "Passwords are stored as salted PBKDF2 hashes. The portal does not store "
    "plain-text passwords."
)
