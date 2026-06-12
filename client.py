import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
import socketio
import threading
import base64
import os

# ── Change this to your server URL after deploying ───────────────────────────
SERVER_URL = "http://localhost:5000"

sio = socketio.Client()

# ── App state ─────────────────────────────────────────────────────────────────
state = {
    "username":  "",
    "role":      "member",
    "room":      "general",
    "rooms":     [],
    "avatar_b64": "",
}

# ════════════════════════════════════════════════════════════════════════════════
#  COLOURS & FONTS  (Discord-inspired dark theme)
# ════════════════════════════════════════════════════════════════════════════════
BG_DARK    = "#1e1f22"
BG_MID     = "#2b2d31"
BG_LIGHT   = "#313338"
SIDEBAR_BG = "#1e1f22"
ACCENT     = "#5865f2"   # blurple
ACCENT2    = "#57f287"   # green for owner badge
MOD_COLOR  = "#fee75c"   # yellow for mod
TEXT_MAIN  = "#dbdee1"
TEXT_MUTED = "#949ba4"
TEXT_WHITE = "#ffffff"
DANGER     = "#ed4245"
FONT_MAIN  = ("Segoe UI", 11)
FONT_BOLD  = ("Segoe UI", 11, "bold")
FONT_SMALL = ("Segoe UI", 9)
FONT_TITLE = ("Segoe UI", 13, "bold")

# ════════════════════════════════════════════════════════════════════════════════
#  HELPERS
# ════════════════════════════════════════════════════════════════════════════════

def encode_image(path):
    with open(path, "rb") as f:
        return base64.b64encode(f.read()).decode()

def make_avatar_label(parent, b64_data, size=36):
    """Return a Label showing a circular-ish avatar or a placeholder."""
    lbl = tk.Label(parent, bg=BG_LIGHT)
    if b64_data:
        try:
            from PIL import Image, ImageTk
            import io
            img_data = base64.b64decode(b64_data)
            img = Image.open(io.BytesIO(img_data)).resize((size, size))
            photo = ImageTk.PhotoImage(img)
            lbl.config(image=photo)
            lbl.image = photo   # keep reference
            return lbl
        except Exception:
            pass
    # Fallback: coloured square with first letter
    canvas = tk.Canvas(parent, width=size, height=size, bg=ACCENT,
                       highlightthickness=0)
    return canvas

def role_tag(role):
    if role == "owner":  return " 👑 OWNER"
    if role == "mod":    return " 🛡️ MOD"
    return ""

def role_color(role):
    if role == "owner": return ACCENT2
    if role == "mod":   return MOD_COLOR
    return TEXT_MAIN

# ════════════════════════════════════════════════════════════════════════════════
#  MAIN APP WINDOW
# ════════════════════════════════════════════════════════════════════════════════

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("PyCord")
        self.geometry("1000x680")
        self.minsize(800, 500)
        self.configure(bg=BG_DARK)
        self.resizable(True, True)

        self._build_login_screen()

    # ── LOGIN SCREEN ──────────────────────────────────────────────────────────

    def _build_login_screen(self):
        self.login_frame = tk.Frame(self, bg=BG_DARK)
        self.login_frame.place(relx=0.5, rely=0.5, anchor="center")

        tk.Label(self.login_frame, text="PyCord", font=("Segoe UI", 28, "bold"),
                 fg=ACCENT, bg=BG_DARK).pack(pady=(0, 4))
        tk.Label(self.login_frame, text="Your mini Discord",
                 font=FONT_SMALL, fg=TEXT_MUTED, bg=BG_DARK).pack(pady=(0, 24))

        # Username
        tk.Label(self.login_frame, text="USERNAME", font=("Segoe UI", 9, "bold"),
                 fg=TEXT_MUTED, bg=BG_DARK).pack(anchor="w")
        self.username_var = tk.StringVar()
        uentry = tk.Entry(self.login_frame, textvariable=self.username_var,
                          font=FONT_MAIN, bg=BG_MID, fg=TEXT_MAIN,
                          insertbackground=TEXT_MAIN, relief="flat",
                          width=28)
        uentry.pack(ipady=8, pady=(2, 12))
        uentry.focus()

        # Description
        tk.Label(self.login_frame, text="DESCRIPTION (optional)",
                 font=("Segoe UI", 9, "bold"), fg=TEXT_MUTED, bg=BG_DARK).pack(anchor="w")
        self.desc_var = tk.StringVar()
        tk.Entry(self.login_frame, textvariable=self.desc_var,
                 font=FONT_MAIN, bg=BG_MID, fg=TEXT_MAIN,
                 insertbackground=TEXT_MAIN, relief="flat",
                 width=28).pack(ipady=8, pady=(2, 12))

        # Avatar
        self.avatar_label = tk.Label(self.login_frame, text="No avatar chosen",
                                     font=FONT_SMALL, fg=TEXT_MUTED, bg=BG_DARK)
        self.avatar_label.pack(pady=(0, 4))
        tk.Button(self.login_frame, text="Choose Avatar",
                  command=self._pick_avatar,
                  bg=BG_MID, fg=TEXT_MAIN, relief="flat",
                  activebackground=BG_LIGHT, cursor="hand2",
                  font=FONT_SMALL, padx=12, pady=6).pack(pady=(0, 20))

        # Server URL
        tk.Label(self.login_frame, text="SERVER URL",
                 font=("Segoe UI", 9, "bold"), fg=TEXT_MUTED, bg=BG_DARK).pack(anchor="w")
        self.server_var = tk.StringVar(value=SERVER_URL)
        tk.Entry(self.login_frame, textvariable=self.server_var,
                 font=FONT_MAIN, bg=BG_MID, fg=TEXT_MAIN,
                 insertbackground=TEXT_MAIN, relief="flat",
                 width=28).pack(ipady=8, pady=(2, 20))

        self.login_error = tk.Label(self.login_frame, text="",
                                    fg=DANGER, bg=BG_DARK, font=FONT_SMALL)
        self.login_error.pack()

        tk.Button(self.login_frame, text="Join Server →",
                  command=self._do_login,
                  bg=ACCENT, fg=TEXT_WHITE, relief="flat",
                  activebackground="#4752c4", cursor="hand2",
                  font=FONT_BOLD, padx=16, pady=10).pack(pady=8)

        self.bind("<Return>", lambda e: self._do_login())

    def _pick_avatar(self):
        path = filedialog.askopenfilename(
            filetypes=[("Images", "*.png *.jpg *.jpeg *.gif *.webp")])
        if path:
            state["avatar_b64"] = encode_image(path)
            self.avatar_label.config(text=f"✅ {os.path.basename(path)}")

    def _do_login(self):
        username = self.username_var.get().strip()
        if not username:
            self.login_error.config(text="Please enter a username.")
            return
        self.login_error.config(text="Connecting…")
        threading.Thread(target=self._connect,
                         args=(username,), daemon=True).start()

    def _connect(self, username):
        try:
            url = self.server_var.get().strip()
            sio.connect(url)
            sio.emit("login", {
                "username":    username,
                "avatar":      state["avatar_b64"],
                "description": self.desc_var.get().strip(),
            })
        except Exception as e:
            self.after(0, lambda: self.login_error.config(
                text=f"Connection failed: {e}"))

    # ── MAIN CHAT SCREEN ──────────────────────────────────────────────────────

    def _build_chat_screen(self):
        self.login_frame.destroy()

        # ── Root layout: sidebar_left | chat_area | sidebar_right
        self.paned = tk.PanedWindow(self, orient="horizontal",
                                    bg=BG_DARK, sashwidth=0)
        self.paned.pack(fill="both", expand=True)

        # Left sidebar
        self.left_sidebar = tk.Frame(self.paned, bg=SIDEBAR_BG, width=220)
        self.paned.add(self.left_sidebar, minsize=180)

        # Chat area
        self.chat_frame = tk.Frame(self.paned, bg=BG_LIGHT)
        self.paned.add(self.chat_frame, minsize=400)

        # Right sidebar (member list)
        self.right_sidebar = tk.Frame(self.paned, bg=BG_MID, width=200)
        self.paned.add(self.right_sidebar, minsize=160)

        self._build_left_sidebar()
        self._build_chat_area()
        self._build_right_sidebar()

    def _build_left_sidebar(self):
        f = self.left_sidebar

        tk.Label(f, text="PyCord", font=FONT_TITLE,
                 fg=TEXT_WHITE, bg=SIDEBAR_BG).pack(pady=(16, 4), padx=16, anchor="w")
        tk.Frame(f, bg=BG_MID, height=1).pack(fill="x", padx=12, pady=4)

        tk.Label(f, text="CHANNELS", font=("Segoe UI", 9, "bold"),
                 fg=TEXT_MUTED, bg=SIDEBAR_BG).pack(anchor="w", padx=16, pady=(8, 2))

        self.room_frame = tk.Frame(f, bg=SIDEBAR_BG)
        self.room_frame.pack(fill="x")

        # Owner: add room button
        if state["role"] == "owner":
            tk.Button(f, text="+ Add Channel",
                      command=self._add_room,
                      bg=SIDEBAR_BG, fg=TEXT_MUTED, relief="flat",
                      activebackground=BG_MID, cursor="hand2",
                      font=FONT_SMALL, anchor="w").pack(
                          fill="x", padx=16, pady=(4, 0))

        tk.Frame(f, bg=BG_MID, height=1).pack(fill="x", padx=12, pady=8)

        # User card at bottom
        bottom = tk.Frame(f, bg=BG_DARK)
        bottom.pack(side="bottom", fill="x", padx=10, pady=10)
        tk.Label(bottom, text=f"  {state['username']}{role_tag(state['role'])}",
                 font=FONT_BOLD, fg=role_color(state["role"]),
                 bg=BG_DARK, anchor="w").pack(fill="x")

    def _refresh_room_buttons(self):
        for w in self.room_frame.winfo_children():
            w.destroy()
        for room in state["rooms"]:
            active = (room == state["room"])
            bg = BG_MID if active else SIDEBAR_BG
            fg = TEXT_WHITE if active else TEXT_MUTED
            btn = tk.Button(self.room_frame, text=f"  # {room}",
                            command=lambda r=room: self._switch_room(r),
                            bg=bg, fg=fg, relief="flat",
                            activebackground=BG_MID, cursor="hand2",
                            font=FONT_MAIN, anchor="w")
            btn.pack(fill="x", padx=8, pady=1, ipady=5)

    def _build_chat_area(self):
        f = self.chat_frame

        # Header
        header = tk.Frame(f, bg=BG_LIGHT, height=52)
        header.pack(fill="x")
        header.pack_propagate(False)
        self.channel_label = tk.Label(header, text=f"# {state['room']}",
                                      font=FONT_TITLE, fg=TEXT_WHITE, bg=BG_LIGHT)
        self.channel_label.pack(side="left", padx=16)

        tk.Frame(f, bg=BG_MID, height=1).pack(fill="x")

        # Message area
        self.msg_canvas = tk.Canvas(f, bg=BG_LIGHT, highlightthickness=0)
        scrollbar = ttk.Scrollbar(f, orient="vertical",
                                  command=self.msg_canvas.yview)
        self.msg_canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self.msg_canvas.pack(fill="both", expand=True)

        self.msg_inner = tk.Frame(self.msg_canvas, bg=BG_LIGHT)
        self.msg_window = self.msg_canvas.create_window(
            (0, 0), window=self.msg_inner, anchor="nw")

        self.msg_inner.bind("<Configure>", self._on_msg_frame_configure)
        self.msg_canvas.bind("<Configure>", self._on_canvas_configure)

        # Input bar
        input_bar = tk.Frame(f, bg=BG_MID, pady=12, padx=12)
        input_bar.pack(fill="x", side="bottom")

        self.msg_entry = tk.Entry(input_bar, font=FONT_MAIN,
                                  bg=BG_LIGHT, fg=TEXT_MAIN,
                                  insertbackground=TEXT_MAIN,
                                  relief="flat")
        self.msg_entry.pack(side="left", fill="x", expand=True,
                            ipady=10, padx=(0, 8))
        self.msg_entry.bind("<Return>", lambda e: self._send_message())

        tk.Button(input_bar, text="Send",
                  command=self._send_message,
                  bg=ACCENT, fg=TEXT_WHITE, relief="flat",
                  activebackground="#4752c4", cursor="hand2",
                  font=FONT_BOLD, padx=14, pady=8).pack(side="left")

    def _on_msg_frame_configure(self, event):
        self.msg_canvas.configure(
            scrollregion=self.msg_canvas.bbox("all"))

    def _on_canvas_configure(self, event):
        self.msg_canvas.itemconfig(self.msg_window, width=event.width)

    def _build_right_sidebar(self):
        f = self.right_sidebar
        tk.Label(f, text="MEMBERS", font=("Segoe UI", 9, "bold"),
                 fg=TEXT_MUTED, bg=BG_MID).pack(anchor="w", padx=12, pady=(12, 4))
        self.member_frame = tk.Frame(f, bg=BG_MID)
        self.member_frame.pack(fill="both", expand=True)

    # ── Room switching ────────────────────────────────────────────────────────

    def _switch_room(self, room_name):
        sio.emit("join_room", room_name)

    def _add_room(self):
        name = simpledialog.askstring("New Channel", "Channel name:",
                                      parent=self)
        if name:
            sio.emit("add_room", name)

    # ── Messaging ─────────────────────────────────────────────────────────────

    def _send_message(self):
        text = self.msg_entry.get().strip()
        if not text:
            return
        sio.emit("send_message", {"message": text})
        self.msg_entry.delete(0, "end")

    def _append_message(self, data):
        row = tk.Frame(self.msg_inner, bg=BG_LIGHT, pady=4)
        row.pack(fill="x", padx=12)

        # Avatar placeholder
        av = tk.Label(row, text="●", fg=ACCENT, bg=BG_LIGHT,
                      font=("Segoe UI", 20))
        av.pack(side="left", padx=(0, 10), anchor="n")

        bubble = tk.Frame(row, bg=BG_LIGHT)
        bubble.pack(side="left", fill="x", expand=True)

        name_color = role_color(data.get("role", "member"))
        header = tk.Frame(bubble, bg=BG_LIGHT)
        header.pack(anchor="w")
        tk.Label(header, text=data["username"] + role_tag(data.get("role", "")),
                 font=FONT_BOLD, fg=name_color, bg=BG_LIGHT).pack(side="left")

        tk.Label(bubble, text=data["message"],
                 font=FONT_MAIN, fg=TEXT_MAIN, bg=BG_LIGHT,
                 wraplength=480, justify="left", anchor="w").pack(anchor="w")

        self.msg_canvas.update_idletasks()
        self.msg_canvas.yview_moveto(1.0)

    def _append_system(self, text):
        lbl = tk.Label(self.msg_inner, text=text,
                       font=FONT_SMALL, fg=TEXT_MUTED, bg=BG_LIGHT)
        lbl.pack(anchor="w", padx=20, pady=2)
        self.msg_canvas.update_idletasks()
        self.msg_canvas.yview_moveto(1.0)

    # ── Member list ───────────────────────────────────────────────────────────

    def _refresh_member_list(self, user_list):
        for w in self.member_frame.winfo_children():
            w.destroy()
        for user in user_list:
            row = tk.Frame(self.member_frame, bg=BG_MID)
            row.pack(fill="x", padx=8, pady=2)
            fg = role_color(user["role"])
            name_lbl = tk.Label(row,
                                text=user["username"] + role_tag(user["role"]),
                                font=FONT_SMALL, fg=fg, bg=BG_MID, anchor="w",
                                cursor="hand2")
            name_lbl.pack(side="left", fill="x", expand=True)

            # Right-click / click for mod actions (owner only)
            if state["role"] == "owner" and user["username"] != state["username"]:
                name_lbl.bind("<Button-1>",
                              lambda e, u=user["username"]: self._mod_menu(u))

    def _mod_menu(self, target):
        menu = tk.Menu(self, tearoff=0, bg=BG_MID, fg=TEXT_MAIN,
                       activebackground=ACCENT, activeforeground=TEXT_WHITE)
        menu.add_command(label=f"Kick {target}",
                         command=lambda: sio.emit("kick_user", target))
        menu.add_command(label=f"Ban {target}",
                         command=lambda: sio.emit("ban_user", target))
        menu.add_separator()
        menu.add_command(label=f"Promote to Mod",
                         command=lambda: sio.emit("promote_user", target))
        menu.add_command(label=f"Demote to Member",
                         command=lambda: sio.emit("demote_user", target))
        menu.tk_popup(self.winfo_pointerx(), self.winfo_pointery())


# ════════════════════════════════════════════════════════════════════════════════
#  SOCKET.IO EVENTS
# ════════════════════════════════════════════════════════════════════════════════

app_ref = None   # set after App() is created

@sio.on("login_success")
def on_login_success(data):
    state["username"] = data["username"]
    state["role"]     = data["role"]
    state["rooms"]    = data["rooms"]
    app_ref.after(0, _show_chat)

def _show_chat():
    app_ref._build_chat_screen()
    app_ref._refresh_room_buttons()

@sio.on("login_error")
def on_login_error(msg):
    app_ref.after(0, lambda: app_ref.login_error.config(text=msg))

@sio.on("room_list")
def on_room_list(rooms):
    state["rooms"] = rooms
    if hasattr(app_ref, "room_frame"):
        app_ref.after(0, app_ref._refresh_room_buttons)

@sio.on("room_changed")
def on_room_changed(room_name):
    state["room"] = room_name
    app_ref.after(0, lambda: (
        app_ref.channel_label.config(text=f"# {room_name}"),
        app_ref._refresh_room_buttons(),
        [w.destroy() for w in app_ref.msg_inner.winfo_children()],
    ))

@sio.on("new_message")
def on_new_message(data):
    if data.get("room") == state["room"]:
        app_ref.after(0, lambda: app_ref._append_message(data))

@sio.on("system_message")
def on_system_message(text):
    if hasattr(app_ref, "msg_inner"):
        app_ref.after(0, lambda: app_ref._append_system(text))

@sio.on("user_list")
def on_user_list(user_list):
    if hasattr(app_ref, "member_frame"):
        app_ref.after(0, lambda: app_ref._refresh_member_list(user_list))

@sio.on("kicked")
def on_kicked(reason):
    app_ref.after(0, lambda: (
        messagebox.showwarning("Removed", reason),
        app_ref.destroy(),
    ))

@sio.on("mod_error")
def on_mod_error(msg):
    app_ref.after(0, lambda: messagebox.showerror("Error", msg))

# ════════════════════════════════════════════════════════════════════════════════
#  ENTRY POINT
# ════════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    app_ref = App()
    app_ref.mainloop()
