from flask import Flask, request
from flask_socketio import SocketIO, emit, join_room, leave_room
import os

app = Flask(__name__)
app.config['SECRET_KEY'] = 'supersecretkey123'
socketio = SocketIO(app, cors_allowed_origins="*", max_http_buffer_size=10 * 1024 * 1024)

# ── Data store ───────────────────────────────────────────────────────────────
users = {}          # sid -> {username, role, avatar_b64, description, room}
rooms = ["general", "random", "gaming"]
OWNER_USERNAME = "Pearcide"   # ← YOUR username – only this user gets owner powers

# ── Helpers ──────────────────────────────────────────────────────────────────

def get_user(sid):
    return users.get(sid)

def find_sid_by_name(username):
    for sid, u in users.items():
        if u["username"].lower() == username.lower():
            return sid
    return None

def broadcast_user_list():
    user_list = [
        {
            "username": u["username"],
            "role":     u["role"],
            "avatar":   u["avatar_b64"],
            "description": u["description"],
        }
        for u in users.values()
    ]
    socketio.emit("user_list", user_list)

# ── Connection ────────────────────────────────────────────────────────────────

@socketio.on("connect")
def on_connect():
    emit("room_list", rooms)

@socketio.on("disconnect")
def on_disconnect():
    user = users.pop(request.sid, None)
    if user:
        socketio.emit("system_message", f"👋 {user['username']} left the server.")
        broadcast_user_list()

# ── Login ─────────────────────────────────────────────────────────────────────

@socketio.on("login")
def on_login(data):
    username    = data.get("username", "").strip()
    avatar_b64  = data.get("avatar", "")
    description = data.get("description", "")

    if not username:
        emit("login_error", "Username cannot be empty.")
        return

    if any(u["username"].lower() == username.lower() for u in users.values()):
        emit("login_error", "That username is already taken.")
        return

    role = "owner" if username == OWNER_USERNAME else "member"
    users[request.sid] = {
        "username":    username,
        "role":        role,
        "avatar_b64":  avatar_b64,
        "description": description,
        "room":        "general",
    }

    join_room("general")
    emit("login_success", {"username": username, "role": role, "rooms": rooms})
    socketio.emit("system_message", f"✅ {username} joined the server!")
    broadcast_user_list()

# ── Rooms ─────────────────────────────────────────────────────────────────────

@socketio.on("join_room")
def on_join_room(room_name):
    user = get_user(request.sid)
    if not user or room_name not in rooms:
        return
    leave_room(user["room"])
    user["room"] = room_name
    join_room(room_name)
    emit("room_changed", room_name)
    emit("system_message", f"You joined #{room_name}")

# ── Messaging ─────────────────────────────────────────────────────────────────

@socketio.on("send_message")
def on_send_message(data):
    user = get_user(request.sid)
    if not user:
        return
    room = user["room"]
    payload = {
        "username": user["username"],
        "role":     user["role"],
        "avatar":   user["avatar_b64"],
        "message":  data.get("message", ""),
        "room":     room,
    }
    socketio.emit("new_message", payload, to=room)

# ── Moderation ────────────────────────────────────────────────────────────────

def owner_check(sid):
    user = get_user(sid)
    return user and user["role"] == "owner"

@socketio.on("ban_user")
def on_ban(target_username):
    if not owner_check(request.sid):
        emit("mod_error", "Only the owner can ban users.")
        return
    sid = find_sid_by_name(target_username)
    if not sid:
        emit("mod_error", f"User '{target_username}' not found.")
        return
    socketio.emit("kicked", "You have been banned from the server.", to=sid)
    socketio.emit("system_message", f"🔨 {target_username} was banned by the owner.")
    users.pop(sid, None)
    broadcast_user_list()

@socketio.on("kick_user")
def on_kick(target_username):
    if not owner_check(request.sid):
        emit("mod_error", "Only the owner can kick users.")
        return
    sid = find_sid_by_name(target_username)
    if not sid:
        emit("mod_error", f"User '{target_username}' not found.")
        return
    socketio.emit("kicked", "You have been kicked from the server.", to=sid)
    socketio.emit("system_message", f"👢 {target_username} was kicked by the owner.")
    users.pop(sid, None)
    broadcast_user_list()

@socketio.on("demote_user")
def on_demote(target_username):
    if not owner_check(request.sid):
        emit("mod_error", "Only the owner can demote users.")
        return
    sid = find_sid_by_name(target_username)
    if not sid:
        emit("mod_error", f"User '{target_username}' not found.")
        return
    users[sid]["role"] = "member"
    socketio.emit("system_message", f"⬇️ {target_username} was demoted to member.")
    broadcast_user_list()

@socketio.on("promote_user")
def on_promote(target_username):
    if not owner_check(request.sid):
        emit("mod_error", "Only the owner can promote users.")
        return
    sid = find_sid_by_name(target_username)
    if not sid:
        emit("mod_error", f"User '{target_username}' not found.")
        return
    users[sid]["role"] = "mod"
    socketio.emit("system_message", f"⬆️ {target_username} was promoted to mod.")
    broadcast_user_list()

@socketio.on("add_room")
def on_add_room(room_name):
    if not owner_check(request.sid):
        emit("mod_error", "Only the owner can add rooms.")
        return
    room_name = room_name.strip().lower().replace(" ", "-")
    if room_name in rooms:
        emit("mod_error", "Room already exists.")
        return
    rooms.append(room_name)
    socketio.emit("room_list", rooms)
    socketio.emit("system_message", f"📢 New channel #{room_name} created!")

# ── Run ───────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    print(f"Server running on port {port}")
    socketio.run(app, host="0.0.0.0", port=port)
