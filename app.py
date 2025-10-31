# app.py
import streamlit as st
from io import BytesIO
from PIL import Image, ImageDraw, ImageFont
import base64
import os
import uuid
import json
from datetime import datetime

# Optional: import openai if you plan to use OpenAI for real image generation
try:
    import openai
except Exception:
    openai = None

# ----------------------
# Configuration & Setup
# ----------------------
st.set_page_config(
    page_title="iGen 🌟",
    page_icon="🌟",
    layout="wide",
)

# ---------- CSS / Styling ----------
st.markdown(
    """
    <style>
    /* Fonts (fallback to system if Google fonts blocked) */
    @import url('https://fonts.googleapis.com/css2?family=Poppins:wght@300;400;600;700&display=swap');

    html, body, [class*="css"]  {
        font-family: 'Poppins', sans-serif;
        background: linear-gradient(180deg, #E9F9FF 0%, #FFFFFF 60%);
    }

    /* Layout */
    .main-container {
        display: grid;
        grid-template-columns: 320px 1fr;
        gap: 20px;
        padding: 20px 24px;
    }

    .sidebar {
        background: white;
        border-radius: 14px;
        padding: 16px;
        box-shadow: 0 6px 18px rgba(3, 24, 45, 0.06);
        height: calc(100vh - 120px);
        overflow: auto;
    }

    .chat-area {
        background: white;
        border-radius: 14px;
        padding: 16px;
        box-shadow: 0 6px 18px rgba(3, 24, 45, 0.06);
        height: calc(100vh - 120px);
        display: flex;
        flex-direction: column;
    }

    .messages {
        overflow: auto;
        padding: 8px;
        flex: 1;
    }

    .message-row {
        display: flex;
        margin-bottom: 12px;
    }

    .user-msg {
        margin-left: auto;
        background: #FFFFFF;
        border: 1px solid rgba(0,191,255,0.18);
        padding: 12px;
        border-radius: 12px;
        max-width: 70%;
        box-shadow: 0 4px 10px rgba(0,0,0,0.03);
    }

    .ai-msg {
        margin-right: auto;
        background: linear-gradient(180deg, rgba(0,191,255,0.08), rgba(0,191,255,0.02));
        padding: 12px;
        border-radius: 12px;
        max-width: 70%;
        box-shadow: 0 4px 10px rgba(0,0,0,0.03);
    }

    .input-area {
        margin-top: 12px;
        display: flex;
        gap: 8px;
    }

    .gen-btn {
        background: #00BFFF;
        color: white;
        border-radius: 10px;
        padding: 10px 16px;
        border: none;
    }

    .gen-btn:hover {
        box-shadow: 0 6px 18px rgba(0,191,255,0.25);
    }

    .logo {
        display: flex;
        align-items: center;
        gap: 12px;
        font-weight: 700;
        font-size: 28px;
        color: #003449;
    }

    /* Star cluster animation */
    .star-wrap {
        position: relative;
        width: 60px;
        height: 60px;
    }
    .star {
        position: absolute;
        left: 8px;
        top: 8px;
        font-size: 28px;
        transform-origin: center;
        animation: pulse 2.6s linear infinite;
    }
    .mini-star {
        position: absolute;
        font-size: 12px;
        color: #ffd700;
        animation: orbit 6s linear infinite;
        opacity: 0.9;
    }
    .ms1 { left: 0px; top: 0px; animation-delay: -1s; }
    .ms2 { left: 44px; top: 2px; animation-delay: -2s; }
    .ms3 { left: 6px; top: 44px; animation-delay: -3s; }
    .ms4 { left: 46px; top: 46px; animation-delay: -4s; }

    @keyframes pulse {
        0% { transform: scale(1); opacity: 0.95; }
        50% { transform: scale(1.08); opacity: 1; }
        100% { transform: scale(1); opacity: 0.95; }
    }

    @keyframes orbit {
        0% { transform: rotate(0deg) translateX(0px); }
        50% { transform: rotate(180deg) translateX(0px); }
        100% { transform: rotate(360deg) translateX(0px); }
    }

    /* Small screens */
    @media only screen and (max-width: 900px) {
        .main-container {
            grid-template-columns: 1fr;
        }
        .sidebar {
            height: auto;
        }
        .chat-area {
            height: auto;
        }
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# ----------------------
# Helper functions
# ----------------------

def init_state():
    if "users" not in st.session_state:
        # Basic user store: {email: password}  (Not secure — demo only)
        st.session_state["users"] = {}
    if "logged_in" not in st.session_state:
        st.session_state["logged_in"] = False
    if "user" not in st.session_state:
        st.session_state["user"] = None
    if "chats" not in st.session_state:
        # chats: {user_email: [ {id, title, created_at, messages: [{role, text, image_bytes (optional)}] } ] }
        st.session_state["chats"] = {}
    if "active_chat_id" not in st.session_state:
        st.session_state["active_chat_id"] = None

init_state()

def save_chat(user_email, chat):
    st.session_state["chats"].setdefault(user_email, [])
    # replace if id exists
    for i, c in enumerate(st.session_state["chats"][user_email]):
        if c["id"] == chat["id"]:
            st.session_state["chats"][user_email][i] = chat
            return
    st.session_state["chats"][user_email].insert(0, chat)  # newest first

def new_chat(title="New Session"):
    return {
        "id": str(uuid.uuid4()),
        "title": title,
        "created_at": datetime.utcnow().isoformat(),
        "messages": []
    }

def add_message_to_active(user_email, role, text=None, image_bytes=None, metadata=None):
    chat_id = st.session_state["active_chat_id"]
    if not chat_id:
        chat = new_chat()
        st.session_state["active_chat_id"] = chat["id"]
        save_chat(user_email, chat)
    else:
        # find chat
        chats = st.session_state["chats"].get(user_email, [])
        chat = next((c for c in chats if c["id"] == chat_id), None)
        if not chat:
            chat = new_chat()
            st.session_state["active_chat_id"] = chat["id"]
            save_chat(user_email, chat)
    message = {"role": role, "text": text, "image": None, "meta": metadata}
    if image_bytes:
        message["image"] = base64.b64encode(image_bytes).decode("utf-8")
    chat["messages"].append(message)
    save_chat(user_email, chat)

def get_active_chat(user_email):
    if st.session_state["active_chat_id"] is None:
        # create new
        chat = new_chat()
        st.session_state["active_chat_id"] = chat["id"]
        save_chat(user_email, chat)
        return chat
    chats = st.session_state["chats"].get(user_email, [])
    chat = next((c for c in chats if c["id"] == st.session_state["active_chat_id"]), None)
    if not chat:
        chat = new_chat()
        st.session_state["active_chat_id"] = chat["id"]
        save_chat(user_email, chat)
    return chat

def clear_history(user_email):
    st.session_state["chats"][user_email] = []
    st.session_state["active_chat_id"] = None

# Utility: create placeholder image with PIL (used when no API key configured)
def make_placeholder_image(prompt_text, size=(512, 512)):
    # create gradient background
    img = Image.new("RGB", size, color=(235, 250, 255))
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("arial.ttf", 16)
    except Exception:
        font = ImageFont.load_default()
    wrapped = "\n".join([prompt_text[i:i+32] for i in range(0, len(prompt_text), 32)])
    draw.multiline_text((20, 20), wrapped, fill=(0, 60, 80), font=font)
    # add a simple star icon
    draw.text((size[0]-60, 10), "🌟", font=font)
    buffer = BytesIO()
    img.save(buffer, format="PNG")
    buffer.seek(0)
    return buffer.read()

# Generate image via provider (OpenAI) if available; otherwise fallback placeholder
def generate_image(prompt_text, uploaded_file=None, size="1024x1024"):
    # If user provided OpenAI key in secrets or env, attempt to use it
    api_key = None
    if st.secrets.get("OPENAI_API_KEY", None):
        api_key = st.secrets["OPENAI_API_KEY"]
    elif os.environ.get("OPENAI_API_KEY"):
        api_key = os.environ.get("OPENAI_API_KEY")

    if api_key and openai:
        try:
            openai.api_key = api_key
            # OpenAI Image create API example (classic)
            # You may need to update according to the SDK you are using.
            # This returns base64 or url depending on API. Here we attempt to use the data: b64_json
            resp = openai.Image.create(
                prompt=prompt_text,
                n=1,
                size=size
            )
            # extract b64
            b64 = resp["data"][0]["b64_json"]
            image_bytes = base64.b64decode(b64)
            return image_bytes
        except Exception as e:
            st.error(f"Image API failed: {e}")
            return make_placeholder_image(prompt_text)
    else:
        # fallback placeholder image
        return make_placeholder_image(prompt_text)

def download_button_bytes(data: bytes, filename: str, label="Download"):
    b64 = base64.b64encode(data).decode()
    href = f'<a href="data:file/octet-stream;base64,{b64}" download="{filename}">{label}</a>'
    return href

# ----------------------
# UI: Welcome / Auth
# ----------------------
def show_welcome():
    st.markdown(
        """
        <div style="display:flex; align-items:center; justify-content:center; gap:16px; margin-top:12px;">
            <div class="star-wrap">
                <div class="star">🌟</div>
                <div class="mini-star ms1">✦</div>
                <div class="mini-star ms2">✦</div>
                <div class="mini-star ms3">✦</div>
                <div class="mini-star ms4">✦</div>
            </div>
            <div style="text-align:left;">
                <div style="font-size:34px; font-weight:700; color:#003449;">iGen <span style="color:#00BFFF">🌟</span></div>
                <div style="color:#003449; margin-top:6px; font-weight:500;">Bring your imagination to life with AI.</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown("<br>", unsafe_allow_html=True)
    cols = st.columns([1, 1, 1])
    with cols[1]:
        if st.button("Get Started (Sign Up)", key="signup_cta"):
            st.session_state["auth_view"] = "signup"
        st.markdown("<br>", unsafe_allow_html=True)
        if st.button("Sign In", key="signin_cta"):
            st.session_state["auth_view"] = "signin"
    st.markdown("<br><hr><br>", unsafe_allow_html=True)
    st.write(
        """
        <div style="text-align:center; color:#003449; font-weight:500;">
            Try it out — type a prompt, upload an image, and click Generate.
        </div>
        """,
        unsafe_allow_html=True,
    )

def show_signup():
    st.header("Create your iGen account")
    email = st.text_input("Email", key="signup_email")
    pwd = st.text_input("Password", type="password", key="signup_pwd")
    if st.button("Create account"):
        if not email or not pwd:
            st.error("Please provide email and password.")
        else:
            if email in st.session_state["users"]:
                st.error("Account exists. Please sign in.")
            else:
                st.session_state["users"][email] = pwd
                st.success("Account created. You are now signed in.")
                st.session_state["logged_in"] = True
                st.session_state["user"] = email
                # initialize chat storage for user
                st.session_state["chats"].setdefault(email, [])
                st.session_state["auth_view"] = None

def show_signin():
    st.header("Welcome back — sign in")
    email = st.text_input("Email", key="signin_email")
    pwd = st.text_input("Password", type="password", key="signin_pwd")
    if st.button("Sign in"):
        if not email or not pwd:
            st.error("Please provide credentials.")
        else:
            if st.session_state["users"].get(email) == pwd:
                st.success("Signed in.")
                st.session_state["logged_in"] = True
                st.session_state["user"] = email
                st.session_state["auth_view"] = None
            else:
                st.error("Invalid credentials. Try again or create an account.")

# ----------------------
# Main App UI
# ----------------------

def main_app():
    user_email = st.session_state["user"]
    # layout: sidebar + chat area
    st.markdown('<div class="main-container">', unsafe_allow_html=True)

    # Sidebar
    st.markdown('<div class="sidebar">', unsafe_allow_html=True)
    st.markdown('<div style="display:flex; justify-content:space-between; align-items:center;">'
                '<div style="display:flex; align-items:center; gap:10px;">'
                '<div style="font-weight:700; font-size:18px; color:#003449;">iGen</div>'
                '<div>🌟</div>'
                '</div>'
                f'<div style="color:#666;">{user_email}</div>'
                '</div>', unsafe_allow_html=True)

    st.markdown("<hr>", unsafe_allow_html=True)
    st.subheader("History")
    user_chats = st.session_state["chats"].get(user_email, [])
    if user_chats:
        for chat in user_chats:
            cols = st.columns([6,1,1])
            with cols[0]:
                if st.button(chat["title"], key=f"open_{chat['id']}"):
                    st.session_state["active_chat_id"] = chat["id"]
            with cols[1]:
                st.write(datetime.fromisoformat(chat["created_at"]).strftime("%Y-%m-%d"))
            with cols[2]:
                if st.button("X", key=f"del_{chat['id']}"):
                    st.session_state["chats"][user_email] = [c for c in user_chats if c["id"] != chat["id"]]
                    if st.session_state["active_chat_id"] == chat["id"]:
                        st.session_state["active_chat_id"] = None
                    st.experimental_rerun()
    else:
        st.write("No history yet. Generate an image to start!")

    st.markdown("<hr>", unsafe_allow_html=True)
    if st.button("New Chat"):
        chat = new_chat()
        save_chat(user_email, chat)
        st.session_state["active_chat_id"] = chat["id"]
    if st.button("Clear All History"):
        clear_history(user_email)
        st.experimental_rerun()

    if st.button("Sign out"):
        st.session_state["logged_in"] = False
        st.session_state["user"] = None
        st.session_state["active_chat_id"] = None
        st.experimental_rerun()

    st.markdown('</div>', unsafe_allow_html=True)  # close sidebar

    # Chat area
    st.markdown('<div class="chat-area">', unsafe_allow_html=True)
    # Top header (title)
    st.markdown(
        """
        <div style="display:flex; align-items:center; justify-content:space-between;">
            <div style="display:flex; align-items:center; gap:12px;">
                <div style="font-size:20px; font-weight:700; color:#003449;">iGen</div>
                <div style="font-size:18px;">🌟</div>
            </div>
            <div style="color:#666;">Sky-blue & white • Chat-style image generator</div>
        </div>
        <hr>
        """,
        unsafe_allow_html=True,
    )

    # messages area
    st.markdown('<div class="messages">', unsafe_allow_html=True)
    chat = get_active_chat(user_email)
    # render messages
    for idx, msg in enumerate(chat["messages"]):
        if msg["role"] == "user":
            st.markdown('<div class="message-row">', unsafe_allow_html=True)
            st.markdown(f'<div class="user-msg">{msg["text"]}</div>', unsafe_allow_html=True)
            st.markdown('</div>', unsafe_allow_html=True)
        else:
            st.markdown('<div class="message-row">', unsafe_allow_html=True)
            # ai message: could have text and/or image
            content_html = ""
            if msg.get("text"):
                content_html += f'<div style="font-weight:600; margin-bottom:8px;">{msg["text"]}</div>'
            if msg.get("image"):
                img_bytes = base64.b64decode(msg["image"])
                b64 = base64.b64encode(img_bytes).decode()
                content_html += f'<img src="data:image/png;base64,{b64}" style="max-width:100%; border-radius:8px; margin-top:6px;" />'
                # add download & regenerate (links as simple buttons)
                # We'll render via st.markdown to keep layout simple
                # For download, create an anchor link
                filename = f"igen_{chat['id']}_{idx}.png"
                dl_href = f'data:file/png;base64,{b64}'
                content_html += f'<div style="margin-top:8px;"><a download="{filename}" href="{dl_href}">Download</a> • <a href="#" onclick="window.parent.postMessage({{type:\'regenerate\', chat_id:\'{chat[\'id\']}\', index:{idx}}}, \'*\')">Regenerate</a></div>'
            else:
                content_html += f'<div>{msg.get("text","")}</div>'
            st.markdown(f'<div class="ai-msg">{content_html}</div>', unsafe_allow_html=True)
            st.markdown('</div>', unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)  # end messages

    # Input area
    st.markdown('<div class="input-area">', unsafe_allow_html=True)
    cols = st.columns([6,2,1])
    with cols[0]:
        prompt = st.text_input("Describe the image you'd like me to create ✨", key="prompt_input")
        uploaded_file = st.file_uploader("Upload an image (optional) — use to modify or inspire", type=["png","jpg","jpeg"], key="upload_input")
    with cols[1]:
        if st.button("Generate", key="generate_btn"):
            if not prompt and not uploaded_file:
                st.error("Please provide a prompt or upload an image with a description.")
            else:
                # Save user prompt as message
                add_message_to_active(user_email, "user", text=prompt)
                # generate
                with st.spinner("Generating image..."):
                    if uploaded_file:
                        # we could pass this to the API (multi-modal); for demo we fallback to prompt-based generation
                        image_bytes = generate_image(prompt or "Image inspired by uploaded file")
                    else:
                        image_bytes = generate_image(prompt or "Abstract artwork")
                # add ai message
                add_message_to_active(user_email, "ai", text=f"Here is an image for: \"{prompt}\"", image_bytes=image_bytes)
                st.experimental_rerun()
    with cols[2]:
        st.write("")  # placeholder for spacing
    st.markdown('</div>', unsafe_allow_html=True)

    st.markdown('</div>', unsafe_allow_html=True)  # close chat-area
    st.markdown('</div>', unsafe_allow_html=True)  # close main-container

    # Listen for regenerate message via JS postMessage (simple technique)
    st.components.v1.html(
        """
        <script>
        window.addEventListener('message', (ev) => {
            try {
                if (ev.data && ev.data.type === 'regenerate') {
                    const payload = ev.data;
                    // forward to Streamlit via window.parent.postMessage with special prefix
                    // We'll use streamlit's built-in postMessage relay by creating an anchor click, but simpler: send a custom event to parent with prefix 'streamlit:'
                    // More reliable approach: use Streamlit's custom component — but for brevity we simply reload page to trigger regen via st.session_state (no-op)
                    window.location.reload();
                }
            } catch(e) { console.error(e); }
        });
        </script>
        """,
        height=0,
    )

# ----------------------
# App flow control
# ----------------------
st.title("")  # keep top spacing minimal

# top show logo & small intro
show_welcome()

# auth view
if not st.session_state["logged_in"]:
    # default auth view variable
    if "auth_view" not in st.session_state:
        st.session_state["auth_view"] = None

    if st.session_state["auth_view"] is None:
        st.info("Sign in or Get Started to begin. (Demo auth is stored in this session only.)")
    elif st.session_state["auth_view"] == "signup":
        show_signup()
    elif st.session_state["auth_view"] == "signin":
        show_signin()
else:
    # show main app
    main_app()

# ----------------------
# Small usage note
# ----------------------
st.markdown(
    """
    <div style="position:fixed; bottom:12px; right:12px; background:rgba(255,255,255,0.9); padding:8px 12px; border-radius:10px; box-shadow:0px 6px 16px rgba(0,0,0,0.06);">
        <small style="color:#003449;">iGen • Sky Blue & White • Demo build</small>
    </div>
    """,
    unsafe_allow_html=True,
)
