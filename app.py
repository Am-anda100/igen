# app.py
import streamlit as st
from PIL import Image
import io
import base64
import sqlite3
import os
import time
import hashlib
import json
import textwrap
import requests

# === CONFIG / CONSTANTS ===
APP_NAME = "iGen"
TAGLINE = "Create anything you imagine — powered by AI."
DB_PATH = "igen.db"
DEFAULT_IMAGE_SIZE = "512x512"  # can be 256x256, 512x512, 1024x1024 (provider dependent)

# === Helpers: DB for demo (SQLite) ===
def init_db():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    c = conn.cursor()
    c.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY,
            email TEXT UNIQUE,
            password_hash TEXT
        )
        """
    )
    c.execute(
        """
        CREATE TABLE IF NOT EXISTS sessions (
            id INTEGER PRIMARY KEY,
            user_email TEXT,
            title TEXT,
            created_at REAL
        )
        """
    )
    c.execute(
        """
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY,
            session_id INTEGER,
            role TEXT,   -- 'user' or 'ai'
            prompt TEXT,
            image_data BLOB,
            image_mime TEXT,
            created_at REAL
        )
        """
    )
    conn.commit()
    return conn

DB = init_db()

# === Auth utilities (demo-purpose only) ===
def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()

def create_user(email: str, password: str) -> bool:
    try:
        cur = DB.cursor()
        cur.execute("INSERT INTO users (email, password_hash) VALUES (?, ?)", (email, hash_password(password)))
        DB.commit()
        return True
    except sqlite3.IntegrityError:
        return False

def authenticate_user(email: str, password: str) -> bool:
    cur = DB.cursor()
    cur.execute("SELECT password_hash FROM users WHERE email = ?", (email,))
    row = cur.fetchone()
    if not row:
        return False
    return row[0] == hash_password(password)

# === Chat + DB operations ===
def create_session(user_email: str, title: str = "New session"):
    cur = DB.cursor()
    cur.execute("INSERT INTO sessions (user_email, title, created_at) VALUES (?, ?, ?)", (user_email, title, time.time()))
    DB.commit()
    return cur.lastrowid

def list_sessions(user_email: str):
    cur = DB.cursor()
    cur.execute("SELECT id, title, created_at FROM sessions WHERE user_email = ? ORDER BY created_at DESC", (user_email,))
    return cur.fetchall()

def add_message(session_id: int, role: str, prompt: str = None, image_bytes: bytes = None, mime: str = "image/png"):
    cur = DB.cursor()
    cur.execute(
        "INSERT INTO messages (session_id, role, prompt, image_data, image_mime, created_at) VALUES (?, ?, ?, ?, ?, ?)",
        (session_id, role, prompt, image_bytes, mime, time.time()),
    )
    DB.commit()
    return cur.lastrowid

def get_messages(session_id: int):
    cur = DB.cursor()
    cur.execute("SELECT id, role, prompt, image_data, image_mime, created_at FROM messages WHERE session_id = ? ORDER BY created_at", (session_id,))
    return cur.fetchall()

# === OpenAI Images integration (Text -> Image) ===
# This example uses the legacy openai python client (openai.Image.create). Make sure you set OPENAI_API_KEY env var.
# You can replace this with Replicate/Stability AI - instructions below.
def generate_image_openai(prompt: str, size: str = DEFAULT_IMAGE_SIZE, n: int = 1):
    """
    Returns list of (bytes, mime) where bytes is PNG image bytes.
    """
    try:
        import openai
    except ImportError:
        st.error("openai library not installed. See requirements.txt.")
        return []

    openai.api_key = os.getenv("OPENAI_API_KEY") or st.secrets.get("OPENAI_API_KEY")
    if not openai.api_key:
        st.error("OPENAI_API_KEY not found. Set environment variable or Streamlit secret.")
        return []

    # Use DALL·E-like Images API
    # NOTE: API specifics change - this pattern matches openai.Image.create
    try:
        response = openai.Image.create(
            prompt=prompt,
            n=n,
            size=size
        )
        results = []
        for item in response["data"]:
            b64 = item["b64_json"]
            image_bytes = base64.b64decode(b64)
            results.append((image_bytes, "image/png"))
        return results
    except Exception as e:
        st.error(f"Image generation error: {e}")
        return []


# === Utility: convert bytes to downloadable link ===
def get_image_download_link(image_bytes: bytes, filename: str = "igen.png"):
    b64 = base64.b64encode(image_bytes).decode()
    href = f'<a href="data:file/png;base64,{b64}" download="{filename}">⬇️ Download</a>'
    return href

# === UI helpers ===
def local_css():
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Poppins:wght@300;400;600;700&display=swap');
        html, body, [class*="css"]  {
            font-family: 'Poppins', sans-serif;
            background-color: #ffffff;
            color: #000000;
        }
        .chat-bubble-user {
            background: #000000;
            color: white;
            padding: 12px;
            border-radius: 16px 16px 4px 16px;
            max-width: 70%;
            margin-left: auto;
        }
        .chat-bubble-ai {
            background: #f5f5f5;
            color: black;
            padding: 12px;
            border-radius: 16px 16px 16px 4px;
            max-width: 70%;
            margin-right: auto;
        }
        .image-output {
            border-radius: 12px;
            box-shadow: 0 6px 20px rgba(0,0,0,0.08);
            max-width: 100%;
            height: auto;
        }
        .small-muted { color: #6b6b6b; font-size:12px; }
        .generate-btn { background-color:#000000;color:#ffffff;padding:10px;border-radius:8px;border: none;cursor:pointer;}
        </style>
        """,
        unsafe_allow_html=True,
    )

def show_welcome():
    st.markdown(
        f"""
        <div style="text-align:center;padding:40px 20px;">
            <h1 style="font-size:48px;margin:8px 0;">{APP_NAME}</h1>
            <p style="font-size:18px;margin:6px 0;color:#555">{TAGLINE}</p>
            <div style="margin-top:18px;">
                <a href="#signup" style="margin-right:12px;padding:10px 18px;border-radius:10px;border:1px solid #000;text-decoration:none;color:#000">Get Started (Sign Up)</a>
                <a href="#signin" style="padding:10px 18px;border-radius:10px;background:#000;color:#fff;text-decoration:none;">Sign In</a>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

# === Streamlit app layout ===
def main():
    st.set_page_config(page_title=APP_NAME, page_icon="🖼️", layout="wide")
    local_css()

    if "user" not in st.session_state:
        st.session_state.user = None
    if "session_id" not in st.session_state:
        st.session_state.session_id = None
    if "ui_mode" not in st.session_state:
        st.session_state.ui_mode = "welcome"  # welcome, dashboard
    if "regenerate_count" not in st.session_state:
        st.session_state.regenerate_count = 0

    # Top bar
    with st.container():
        cols = st.columns([1, 4, 1])
        with cols[0]:
            st.markdown(f"### {APP_NAME}")
        with cols[1]:
            st.markdown(f"#### <span style='color:#6b6b6b'>{TAGLINE}</span>", unsafe_allow_html=True)
        with cols[2]:
            if st.session_state.user:
                st.markdown(f"Signed in as **{st.session_state.user}**")
                if st.button("Sign out"):
                    st.session_state.user = None
                    st.session_state.session_id = None
                    st.session_state.ui_mode = "welcome"
            else:
                if st.button("Sign in / Sign up"):
                    st.session_state.ui_mode = "welcome"

    st.markdown("---")

    # === WELCOME / AUTH FLOW ===
    if not st.session_state.user or st.session_state.ui_mode == "welcome":
        left, right = st.columns([1, 1])
        with left:
            show_welcome()
        with right:
            st.markdown("### Sign in")
            with st.form("signin", clear_on_submit=False):
                email = st.text_input("Email", key="signin_email")
                password = st.text_input("Password", type="password", key="signin_pwd")
                submitted = st.form_submit_button("Sign in")
                if submitted:
                    if authenticate_user(email.strip().lower(), password):
                        st.success("Signed in!")
                        st.session_state.user = email.strip().lower()
                        # load or create default session
                        sessions = list_sessions(st.session_state.user)
                        if sessions:
                            st.session_state.session_id = sessions[0][0]
                        else:
                            st.session_state.session_id = create_session(st.session_state.user, title="My First Session")
                        st.session_state.ui_mode = "dashboard"
                        st.experimental_rerun()
                    else:
                        st.error("Invalid credentials. Or create a new account below.")

            st.markdown("### Create an account")
            with st.form("signup", clear_on_submit=False):
                s_email = st.text_input("Email", key="signup_email")
                s_password = st.text_input("Password", type="password", key="signup_pwd")
                s_confirm = st.text_input("Confirm password", type="password", key="signup_confirm")
                submitted_s = st.form_submit_button("Create account")
                if submitted_s:
                    if s_password != s_confirm:
                        st.error("Passwords do not match.")
                    else:
                        ok = create_user(s_email.strip().lower(), s_password)
                        if ok:
                            st.success("Account created. Please sign in.")
                        else:
                            st.error("Account already exists. Try signing in.")

        st.stop()

    # === DASHBOARD ===
    if st.session_state.user and st.session_state.ui_mode == "dashboard":
        # ensure there's a session
        if not st.session_state.session_id:
            st.session_state.session_id = create_session(st.session_state.user, title="New session")

        # Layout: left sidebar for sessions; center chat; right optional tips
        sidebar_col, main_col, right_col = st.columns([1, 3, 1])

        # ---------- Sidebar ----------
        with sidebar_col:
            st.markdown("#### History")
            if st.button("+ New Chat"):
                st.session_state.session_id = create_session(st.session_state.user, title="New session")
                st.experimental_rerun()

            sessions = list_sessions(st.session_state.user)
            for sid, title, created in sessions:
                created_str = time.strftime("%Y-%m-%d %H:%M", time.localtime(created))
                label = f"{title} — {created_str}"
                if st.button(label, key=f"session_{sid}"):
                    st.session_state.session_id = sid
                    st.experimental_rerun()

            if st.button("Clear all history"):
                # WARNING: quick destructive action for demo only
                if st.button("Confirm clear (irreversible)"):
                    cur = DB.cursor()
                    cur.execute("DELETE FROM sessions WHERE user_email = ?", (st.session_state.user,))
                    cur.execute("DELETE FROM messages WHERE session_id NOT IN (SELECT id FROM sessions)")
                    DB.commit()
                    st.success("History cleared.")
                    st.experimental_rerun()

        # ---------- Right tips ----------
        with right_col:
            st.markdown("#### Tips")
            st.markdown("- Try prompts like: *“A watercolor fox in a cityscape”*")
            st.markdown("- Upload a photo and ask: *“Turn this into cyberpunk style”*")
            st.markdown("- Click **Regenerate** to try variations")
            st.markdown("---")
            st.markdown("Provider:")
            st.markdown("- This demo uses **OpenAI Images** by default. You can swap to Replicate or Stability for image-to-image editing.")

        # ---------- Main chat area ----------
        with main_col:
            st.markdown("### Chat")
            messages = get_messages(st.session_state.session_id)

            # display messages
            for mid, role, prompt, image_data, mime, created in messages:
                if role == "user":
                    st.markdown(f"<div class='chat-bubble-user'>{st.markdown(prompt, unsafe_allow_html=True)}</div>", unsafe_allow_html=True)
                else:
                    # AI message: could contain image
                    if image_data:
                        try:
                            img = Image.open(io.BytesIO(image_data))
                            st.image(img, caption=prompt or "AI image", use_column_width=True, output_format="PNG")
                            cols = st.columns([1, 5])
                            with cols[0]:
                                if st.button("Regenerate", key=f"regen_{mid}"):
                                    # regenerate using same prompt
                                    st.session_state.regenerate_count += 1
                                    results = generate_image_openai(prompt)
                                    if results:
                                        img_bytes, mime = results[0]
                                        add_message(st.session_state.session_id, "ai", prompt=prompt, image_bytes=img_bytes, mime=mime)
                                        st.experimental_rerun()
                            with cols[1]:
                                st.markdown(get_image_download_link(image_data, filename=f"igen_{mid}.png"), unsafe_allow_html=True)
                        except Exception as e:
                            st.write("AI:", prompt)
                    else:
                        st.markdown(f"<div class='chat-bubble-ai'>{prompt}</div>", unsafe_allow_html=True)

            st.markdown("---")
            # Input area
            with st.form("prompt_form", clear_on_submit=False):
                prompt_text = st.text_area("Describe what you'd like me to create...", height=100, placeholder="e.g., A golden robot painting a sunset", key="prompt_input")
                uploaded_file = st.file_uploader("Upload an image to remix (optional)", type=["png","jpg","jpeg"], key="upload")
                cols = st.columns([1,1,1])
                with cols[0]:
                    size = st.selectbox("Image size", ["256x256", "512x512", "1024x1024"], index=1)
                with cols[1]:
                    n_images = st.slider("Images", 1, 1, 2, 1)
                with cols[2]:
                    submit = st.form_submit_button("Generate", use_container_width=True)

                if submit:
                    prompt_text = prompt_text.strip()
                    if not prompt_text and not uploaded_file:
                        st.warning("Please provide a prompt or upload an image.")
                    else:
                        # Save user message
                        add_message(st.session_state.session_id, "user", prompt=prompt_text)

                        # Branch: text-only vs upload+prompt
                        if uploaded_file:
                            # Demo: show uploaded image and generate a related image using prompt context.
                            uploaded_bytes = uploaded_file.read()
                            add_message(st.session_state.session_id, "ai", prompt="Uploaded image (original)", image_bytes=uploaded_bytes, mime=uploaded_file.type)
                            # For real image-to-image editing, integrate Replicate or Stable Diffusion in your provider of choice.
                            # Here we generate a new image using the user's textual description appended with a note.
                            composite_prompt = f"Based on the uploaded image, {prompt_text}"
                            with st.spinner("Generating image (based on uploaded image + prompt)..."):
                                results = generate_image_openai(composite_prompt, size=size, n=n_images)
                                if results:
                                    for img_bytes, mime in results:
                                        add_message(st.session_state.session_id, "ai", prompt=prompt_text, image_bytes=img_bytes, mime=mime)
                                    st.success("Generated.")
                                else:
                                    st.error("Failed to generate.")
                        else:
                            with st.spinner("Generating image..."):
                                results = generate_image_openai(prompt_text, size=size, n=n_images)
                                if results:
                                    for img_bytes, mime in results:
                                        add_message(st.session_state.session_id, "ai", prompt=prompt_text, image_bytes=img_bytes, mime=mime)
                                    st.success("Generated.")
                                else:
                                    st.error("Failed to generate.")
                        st.experimental_rerun()

if __name__ == "__main__":
    main()
