import os, time, secrets, hashlib, hmac, random, re
from pathlib import Path
from typing import Optional
from fastapi import FastAPI, Header, HTTPException, Depends, UploadFile, File, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
import mimetypes
from .database import connect, init_db

BASE = Path(__file__).resolve().parent.parent
FRONT = BASE / "frontend"
app = FastAPI(title="Naji API", version="0.3.2")

class ChatSocketManager:
    def __init__(self):
        self.connections = {}

    async def connect(self, chat_id, websocket):
        await websocket.accept()
        self.connections.setdefault(chat_id, set()).add(websocket)

    def disconnect(self, chat_id, websocket):
        peers = self.connections.get(chat_id)
        if peers:
            peers.discard(websocket)
            if not peers:
                self.connections.pop(chat_id, None)

    async def broadcast(self, chat_id, payload):
        peers = list(self.connections.get(chat_id, set()))
        for peer in peers:
            try:
                await peer.send_json(payload)
            except Exception:
                self.disconnect(chat_id, peer)

chat_sockets = ChatSocketManager()
Path("/data").mkdir(parents=True, exist_ok=True)
UPLOAD_DIR = Path("/data/uploads")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
# Master administrator credentials; override them with environment variables in production.
MASTER_ADMIN_ID = "3410845450"
MASTER_ADMIN_PASSWORD = (os.getenv("NAJI_MASTER_ADMIN_PASSWORD") or "armanjj4214#####backback").strip()
# Shared one-time opening password. Can be overridden with NAJI_LAUNCH_PASSWORD.
LAUNCH_PASSWORD = os.getenv("NAJI_LAUNCH_PASSWORD", "armangh4214new")
FIRST_USER_ID = "3410845450"
SECRET_KEY_FILE = Path("/data/.secret_key")
if not SECRET_KEY_FILE.exists():
    SECRET_KEY_FILE.write_text(secrets.token_hex(32), encoding="utf-8")
def signing_secret():
    return os.getenv("NAJI_SECRET_KEY") or SECRET_KEY_FILE.read_text(encoding="utf-8").strip()
init_db()

def now(): return int(time.time())
def get_user(token: Optional[str]):
    if not token: raise HTTPException(401, "شناسه دستگاه پیدا نشد.")
    # A signed, short-lived master session lets the owner sign in from another
    # device without replacing the normal device token stored on the account.
    if token.startswith("master-session:"):
        try:
            _, expiry, nonce, sig = token.split(":", 3)
            raw = f"master-session:{expiry}:{nonce}"
            expected = hmac.new(signing_secret().encode(), raw.encode(), hashlib.sha256).hexdigest()
            if int(expiry) < now() or not hmac.compare_digest(sig, expected):
                raise ValueError("expired or invalid")
            master = user_by_id(MASTER_ADMIN_ID)
            if not master:
                raise ValueError("master account missing")
            return master
        except Exception:
            raise HTTPException(401, "نشست مدیریت معتبر نیست یا منقضی شده است؛ دوباره وارد شوید.")
    with connect() as db:
        row = db.execute("SELECT * FROM users WHERE device_token=?", (token,)).fetchone()
    if not row: raise HTTPException(401, "دستگاه شناسایی نشد؛ صفحه را تازه‌سازی کنید.")
    return dict(row)

def current_user(x_device_token: Optional[str] = Header(default=None)):
    return get_user(x_device_token)

def user_by_id(uid):
    with connect() as db:
        row = db.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    return dict(row) if row else None

def ensure_dm(db, a, b):
    rows = db.execute("""
      SELECT c.id FROM chats c
      JOIN chat_members m1 ON m1.chat_id=c.id AND m1.user_id=?
      JOIN chat_members m2 ON m2.chat_id=c.id AND m2.user_id=?
      WHERE c.kind='dm' LIMIT 1
    """, (a,b)).fetchone()
    if rows: return rows["id"]
    other = db.execute("SELECT name FROM users WHERE id=?", (b,)).fetchone()
    me = db.execute("SELECT name FROM users WHERE id=?", (a,)).fetchone()
    title = other["name"] if other else b
    cur = db.execute("INSERT INTO chats(kind,title,owner_id,created_at) VALUES('dm',?,?,?)",
                     (title,a,now()))
    cid = cur.lastrowid
    db.executemany("INSERT INTO chat_members(chat_id,user_id,joined_at) VALUES(?,?,?)",
                   [(cid,a,now()),(cid,b,now())])
    return cid

def chat_for_member(db, chat_id, uid):
    row = db.execute("SELECT 1 FROM chat_members WHERE chat_id=? AND user_id=?", (chat_id,uid)).fetchone()
    if not row: raise HTTPException(403, "عضو این گفتگو نیستید.")
    return db.execute("SELECT * FROM chats WHERE id=?", (chat_id,)).fetchone()

def plus_active(u): return int(u["plus_until"]) > now()

def ensure_global_chat(db):
    row = db.execute("SELECT id FROM chats WHERE kind='global' ORDER BY id LIMIT 1").fetchone()
    if row:
        return row["id"]
    cur = db.execute(
        "INSERT INTO chats(kind,title,avatar,owner_id,discoverable,created_at) VALUES('global','چت جهانی','',NULL,0,?)",
        (now(),)
    )
    return cur.lastrowid

def admin_token_valid(token, u):
    if not token:
        return False
    try:
        check_admin_token(token, u)
        return True
    except HTTPException:
        return False

def admin_status(uid):
    if uid == MASTER_ADMIN_ID:
        return "active"
    with connect() as db:
        row = db.execute("SELECT status FROM admin_users WHERE user_id=?", (uid,)).fetchone()
    return row["status"] if row else None

def password_hash(password, salt=None):
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 240000)
    return salt.hex() + ":" + digest.hex()

def password_matches(password, stored):
    try:
        salt_hex, digest_hex = stored.split(":", 1)
        actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), 240000).hex()
        return hmac.compare_digest(actual, digest_hex)
    except Exception:
        return False

class ProfileUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=32)
    avatar: str = Field(default="", max_length=500)
    theme: str = "default"

class NewDM(BaseModel):
    target_id: str = Field(pattern=r"^\d{10}$")

class NewGroup(BaseModel):
    name: str = Field(min_length=2, max_length=40)
    avatar: str = Field(default="", max_length=500)
    discoverable: bool = True

class SendMessage(BaseModel):
    body: str = Field(min_length=1, max_length=4000)
    message_type: str = "text"
    reply_to: Optional[int] = None

class Transfer(BaseModel):
    amount: int = Field(ge=1, le=1000000)

class GroupUpdate(BaseModel):
    name: str = Field(min_length=2, max_length=40)
    avatar: str = Field(default="", max_length=500)

class OwnershipRequest(BaseModel):
    target_id: str = Field(pattern=r"^\d{10}$")

class OrderRequest(BaseModel):
    product_key: str

class AdminLogin(BaseModel):
    password: str

class AdminActivate(BaseModel):
    password: str = Field(min_length=8, max_length=200)
    confirm_password: str = Field(min_length=8, max_length=200)

class OrderDecision(BaseModel):
    approve: bool

@app.get("/")
def home(): return FileResponse(FRONT / "index.html")

@app.get("/api/launch/status")
def launch_status():
    with connect() as db:
        row = db.execute("SELECT launched FROM launch_state WHERE id=1").fetchone()
    return {"launched": bool(row and row["launched"])}

class LaunchUnlock(BaseModel):
    password: str = Field(min_length=1, max_length=200)

@app.post("/api/launch/unlock")
def launch_unlock(data: LaunchUnlock):
    if not hmac.compare_digest(data.password, LAUNCH_PASSWORD):
        raise HTTPException(403, "رمز افتتاح ناجی اشتباه است.")

    token = secrets.token_urlsafe(32)
    with connect() as db:
        # Serialize simultaneous unlock attempts: exactly one request can create
        # the first account and claim the fixed first-user ID.
        db.execute("BEGIN IMMEDIATE")
        state_row = db.execute("SELECT launched FROM launch_state WHERE id=1").fetchone()
        if state_row and state_row["launched"]:
            return {"launched": True, "already_open": True}

        collision = db.execute("SELECT 1 FROM users WHERE id=?", (FIRST_USER_ID,)).fetchone()
        if collision:
            raise HTTPException(409, "شناسه اولین کاربر از قبل در دیتابیس وجود دارد؛ نیاز به بررسی دیتابیس است.")

        created = now()
        db.execute("INSERT INTO users(id,device_token,created_at) VALUES(?,?,?)",
                   (FIRST_USER_ID, token, created))
        global_id = ensure_global_chat(db)
        db.execute("INSERT OR IGNORE INTO chat_members(chat_id,user_id,joined_at) VALUES(?,?,?)",
                   (global_id, FIRST_USER_ID, created))
        db.execute("UPDATE launch_state SET launched=1, launched_at=? WHERE id=1", (created,))
    return {"launched": True, "first_user": True, "token": token, "user_id": FIRST_USER_ID}

@app.post("/api/upload")
async def upload_media(file: UploadFile = File(...), u=Depends(current_user)):
    allowed = {
        "image/jpeg", "image/png", "image/webp", "image/gif",
        "video/mp4", "video/webm", "audio/mpeg", "audio/mp4",
        "audio/ogg", "audio/wav", "audio/webm", "audio/aac"
    }
    content_type = (file.content_type or "").lower()
    if content_type not in allowed:
        raise HTTPException(415, "این نوع فایل پشتیبانی نمی‌شود.")
    data = await file.read(20 * 1024 * 1024 + 1)
    if not data or len(data) > 20 * 1024 * 1024:
        raise HTTPException(413, "حجم فایل باید حداکثر ۲۰ مگابایت باشد.")
    ext = Path(file.filename or "").suffix.lower()
    if not ext or len(ext) > 8:
        ext = mimetypes.guess_extension(content_type) or ".bin"
    safe_name = secrets.token_hex(16) + ext
    (UPLOAD_DIR / safe_name).write_bytes(data)
    kind = "image" if content_type.startswith("image/") else "video" if content_type.startswith("video/") else "audio"
    return {"url": f"/api/media/{safe_name}", "kind": kind, "name": Path(file.filename or safe_name).name}

@app.get("/api/media/{filename}")
def get_uploaded_media(filename: str):
    # Serve uploads through an explicit API route as well as the legacy /uploads mount.
    # Resolve and validate the filename to prevent path traversal.
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}\.[A-Za-z0-9]{1,8}", filename):
        raise HTTPException(404, "فایل پیدا نشد.")
    path = (UPLOAD_DIR / filename).resolve()
    if path.parent != UPLOAD_DIR.resolve() or not path.is_file():
        raise HTTPException(404, "فایل پیدا نشد.")
    media_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    return FileResponse(path, media_type=media_type, headers={"Cache-Control": "public, max-age=86400", "X-Content-Type-Options": "nosniff"})

@app.get("/api/bootstrap")
def bootstrap(x_admin_token: Optional[str] = Header(default=None), u=Depends(current_user)):
    with connect() as db:
        global_id = ensure_global_chat(db)
        db.execute("INSERT OR IGNORE INTO chat_members(chat_id,user_id,joined_at) VALUES(?,?,?)", (global_id,u["id"],now()))
        # The global room represents the whole registered player base, including offline accounts.
        db.execute("INSERT OR IGNORE INTO chat_members(chat_id,user_id,joined_at) SELECT ?,id,created_at FROM users", (global_id,))
        chats = db.execute("""
          SELECT c.id,c.kind,
            CASE WHEN c.kind='dm' THEN (SELECT u2.name FROM chat_members x JOIN users u2 ON u2.id=x.user_id WHERE x.chat_id=c.id AND x.user_id<>? LIMIT 1) ELSE c.title END AS title,
            CASE WHEN c.kind='dm' THEN (SELECT u2.avatar FROM chat_members x JOIN users u2 ON u2.id=x.user_id WHERE x.chat_id=c.id AND x.user_id<>? LIMIT 1) ELSE c.avatar END AS avatar,
            c.owner_id,c.discoverable,
            (SELECT COUNT(*) FROM chat_members cm WHERE cm.chat_id=c.id) AS member_count,
            (SELECT body FROM messages m WHERE m.chat_id=c.id ORDER BY id DESC LIMIT 1) AS last_message,
            (SELECT created_at FROM messages m WHERE m.chat_id=c.id ORDER BY id DESC LIMIT 1) AS last_time
          FROM chats c JOIN chat_members cm ON cm.chat_id=c.id
          WHERE cm.user_id=? AND NOT EXISTS(SELECT 1 FROM hidden_chats h WHERE h.user_id=? AND h.chat_id=c.id)
          ORDER BY CASE WHEN c.kind='global' THEN 0 ELSE 1 END, COALESCE(last_time,c.created_at) DESC
        """,(u["id"],u["id"],u["id"],u["id"])).fetchall()
        claim = db.execute("SELECT claimed_at FROM wheel_claims WHERE user_id=?", (u["id"],)).fetchone()
    active_admin = admin_token_valid(x_admin_token, u)
    with connect() as db:
        owned = [r[0] for r in db.execute("SELECT theme FROM owned_themes WHERE user_id=?",(u["id"],)).fetchall()]
    return {"user": {**u, "plus": plus_active(u), "admin": active_admin, "rank": "Admin" if active_admin else ("Plus" if plus_active(u) else "Member"), "owned_themes": owned},
            "admin_active": active_admin,
            "chats":[dict(x) for x in chats],
            "wheel_next": (claim["claimed_at"]+86400 if claim else 0),
            "server_time":now()}

@app.get("/api/users/{user_id}/profile")
def public_profile(user_id: str, u=Depends(current_user)):
    target=user_by_id(user_id)
    if not target: raise HTTPException(404,"کاربر پیدا نشد.")
    status=admin_status(user_id)
    is_admin=(user_id==MASTER_ADMIN_ID or status=="active")
    return {"id":target["id"],"name":target["name"],"avatar":target["avatar"],
            "rank":"Admin" if is_admin else ("Plus" if plus_active(target) else "Member")}

@app.post("/api/profile")
def update_profile(data: ProfileUpdate, u=Depends(current_user)):
    if data.theme not in {"default","blue","purple","blackred","yellowred"}:
        raise HTTPException(400,"تم نامعتبر است.")
    with connect() as db:
        if data.theme in {"blackred","yellowred"} and not db.execute("SELECT 1 FROM owned_themes WHERE user_id=? AND theme=?",(u["id"],data.theme)).fetchone():
            raise HTTPException(403,"ابتدا باید این تم را خریداری کنید.")
        db.execute("UPDATE users SET name=?,avatar=?,theme=? WHERE id=?",
                   (data.name.strip(),data.avatar.strip(),data.theme,u["id"]))
    return {"ok":True}

@app.post("/api/wheel")
def spin_wheel(u=Depends(current_user)):
    with connect() as db:
        claim = db.execute("SELECT claimed_at FROM wheel_claims WHERE user_id=?", (u["id"],)).fetchone()
        if claim and now() < claim["claimed_at"]+86400:
            raise HTTPException(429,"گردونه هنوز آماده نیست.")
        prizes = [0,1,2,3,4,5]
        prize = random.choice(prizes)
        db.execute("INSERT OR REPLACE INTO wheel_claims(user_id,claimed_at) VALUES(?,?)",(u["id"],now()))
        db.execute("UPDATE users SET nobi=nobi+? WHERE id=?",(prize,u["id"]))
    return {"prize":prize,"next_at":now()+86400}

PRODUCTS = {
 "plus":("پلاس یک هفته‌ای",50000,{"nobi":15,"plus_days":7}),
 "normal":("بسته عادی",10000,{"nobi":10}),
 "special":("بسته خاص",28000,{"nobi":30}),
 "rare":("بسته کمیاب",55000,{"nobi":60}),
 "legendary":("بسته افسانه‌ای",90000,{"nobi":100,"plus_days":1}),
}

@app.post("/api/orders")
def create_order(data: OrderRequest, u=Depends(current_user)):
    if data.product_key not in PRODUCTS: raise HTTPException(404,"بسته پیدا نشد.")
    name,price,reward = PRODUCTS[data.product_key]
    with connect() as db:
        # one dedicated support conversation per buyer, reused for their orders
        row = db.execute("""
          SELECT c.id FROM chats c JOIN chat_members m ON m.chat_id=c.id
          WHERE c.kind='support' AND m.user_id=? LIMIT 1
        """,(u["id"],)).fetchone()
        if row: cid=row["id"]
        else:
            cur=db.execute("INSERT INTO chats(kind,title,owner_id,created_at) VALUES('support','ارتباط برای فروش',?,?)",(u["id"],now()))
            cid=cur.lastrowid
            db.execute("INSERT INTO chat_members(chat_id,user_id,joined_at) VALUES(?,?,?)",(cid,u["id"],now()))
        cur=db.execute("""INSERT INTO orders(user_id,product_key,product_name,price,support_chat_id,created_at)
                          VALUES(?,?,?,?,?,?)""",(u["id"],data.product_key,name,price,cid,now()))
        oid=cur.lastrowid
        db.execute("""INSERT INTO messages(chat_id,sender_id,body,message_type,created_at)
                      VALUES(?,?,?,'order',?)""",(cid,u["id"],f"سفارش #{oid}: {name} — {price:,} تومان. لطفاً برای پرداخت با پشتیبانی هماهنگ کنید.",now()))
    return {"ok":True,"chat_id":cid,"order_id":oid,"message":"گفتگوی اختصاصی پشتیبانی خرید و فروش ساخته شد."}

@app.get("/api/groups/search")
def search_groups(q: str="", u=Depends(current_user)):
    with connect() as db:
        if q.strip():
            rows=db.execute("""SELECT c.id,c.title,c.avatar,c.created_at,
              (SELECT COUNT(*) FROM chat_members m WHERE m.chat_id=c.id) member_count
              FROM chats c WHERE c.kind='group' AND c.discoverable=1 AND c.title LIKE ?
              ORDER BY member_count DESC LIMIT 30""", (f"%{q[:40]}%",)).fetchall()
            return [dict(r) for r in rows]
        base = """SELECT c.id,c.title,c.avatar,c.created_at,
          (SELECT COUNT(*) FROM chat_members m WHERE m.chat_id=c.id) member_count,
          (SELECT COUNT(*) FROM messages x WHERE x.chat_id=c.id AND x.created_at>=?) recent_messages,
          (SELECT COUNT(*) FROM chat_members n WHERE n.chat_id=c.id AND n.joined_at>=?) recent_members
          FROM chats c WHERE c.kind='group' AND c.discoverable=1"""
        rows=[dict(r) for r in db.execute(base,(now()-7*86400,now()-7*86400)).fetchall()]
        top=sorted(rows,key=lambda x:x['member_count'],reverse=True)[:3]
        top_ids={x['id'] for x in top}
        growing=sorted((x for x in rows if x['id'] not in top_ids and x['recent_messages']>0 and x['recent_members']>0),key=lambda x:(x['recent_messages']*2+x['recent_members']*5,x['recent_messages'],x['recent_members']),reverse=True)[:5]
        used=top_ids|{x['id'] for x in growing}
        newest=sorted((x for x in rows if x['id'] not in used),key=lambda x:x['created_at'],reverse=True)[:2]
        return {"top":top,"growing":growing,"new":newest}

@app.post("/api/dm")
def create_dm(data: NewDM, u=Depends(current_user)):
    if data.target_id==u["id"]: raise HTTPException(400,"نمی‌توانید با خودتان گفتگو بسازید.")
    target=user_by_id(data.target_id)
    if not target: raise HTTPException(404,"کاربری با این شناسه پیدا نشد.")
    with connect() as db:
        if db.execute("SELECT 1 FROM user_blocks WHERE (blocker_id=? AND blocked_id=?) OR (blocker_id=? AND blocked_id=?)",(u["id"],data.target_id,data.target_id,u["id"])).fetchone():
            raise HTTPException(403,"امکان شروع گفتگو با این کاربر وجود ندارد.")
        cid=ensure_dm(db,u["id"],data.target_id)
        db.execute("DELETE FROM hidden_chats WHERE chat_id=? AND user_id IN (?,?)",(cid,u["id"],data.target_id))
    return {"chat_id":cid}

@app.post("/api/groups")
def create_group(data: NewGroup, u=Depends(current_user)):
    cost=5 if plus_active(u) else 20
    with connect() as db:
        fresh=db.execute("SELECT * FROM users WHERE id=?",(u["id"],)).fetchone()
        if fresh["nobi"]<cost: raise HTTPException(400,f"برای ساخت گروه {cost} نوبی لازم دارید.")
        db.execute("UPDATE users SET nobi=nobi-? WHERE id=?",(cost,u["id"]))
        cur=db.execute("""INSERT INTO chats(kind,title,avatar,owner_id,discoverable,created_at)
                          VALUES('group',?,?,?,?,?)""",(data.name.strip(),data.avatar.strip(),u["id"],int(data.discoverable),now()))
        cid=cur.lastrowid
        db.execute("INSERT INTO chat_members(chat_id,user_id,joined_at) VALUES(?,?,?)",(cid,u["id"],now()))
    return {"chat_id":cid,"cost":cost}

@app.post("/api/groups/{chat_id}/join")
def join_group(chat_id:int,u=Depends(current_user)):
    with connect() as db:
        row=db.execute("SELECT * FROM chats WHERE id=? AND kind='group' AND discoverable=1",(chat_id,)).fetchone()
        if not row: raise HTTPException(404,"گروه پیدا نشد.")
        db.execute("INSERT OR IGNORE INTO chat_members(chat_id,user_id,joined_at) VALUES(?,?,?)",(chat_id,u["id"],now()))
    return {"ok":True}

@app.patch("/api/groups/{chat_id}")
def update_group(chat_id:int,data:GroupUpdate,u=Depends(current_user)):
    with connect() as db:
        chat=chat_for_member(db,chat_id,u["id"])
        if chat["kind"]!="group" or chat["owner_id"]!=u["id"]:
            raise HTTPException(403,"فقط مالک گروه می‌تواند اطلاعات آن را تغییر دهد.")
        db.execute("UPDATE chats SET title=?,avatar=? WHERE id=?",(data.name.strip(),data.avatar.strip(),chat_id))
    return {"ok":True}

@app.post("/api/groups/{chat_id}/leave")
def leave_group(chat_id:int,u=Depends(current_user)):
    with connect() as db:
        chat=chat_for_member(db,chat_id,u["id"])
        if chat["kind"]!="group": raise HTTPException(400,"این گفتگو گروه نیست.")
        if chat["owner_id"]==u["id"]: raise HTTPException(400,"مالک گروه ابتدا باید مالکیت را منتقل کند.")
        db.execute("DELETE FROM chat_members WHERE chat_id=? AND user_id=?",(chat_id,u["id"]))
    return {"ok":True}

@app.post("/api/groups/{chat_id}/ownership-request")
def request_group_ownership(chat_id:int,data:OwnershipRequest,u=Depends(current_user)):
    if data.target_id==u["id"]: raise HTTPException(400,"شناسه خودتان را وارد نکنید.")
    with connect() as db:
        chat=chat_for_member(db,chat_id,u["id"])
        if chat["kind"]!="group" or chat["owner_id"]!=u["id"]: raise HTTPException(403,"فقط مالک گروه می‌تواند انتقال مالکیت را درخواست کند.")
        target=db.execute("SELECT id,name,avatar FROM users WHERE id=?",(data.target_id,)).fetchone()
        if not target: raise HTTPException(404,"کاربری با این شناسه پیدا نشد.")
        db.execute("INSERT OR IGNORE INTO chat_members(chat_id,user_id,joined_at) VALUES(?,?,?)",(chat_id,data.target_id,now()))
        pending=db.execute("SELECT id FROM group_transfer_requests WHERE chat_id=? AND status='pending'",(chat_id,)).fetchone()
        if pending: raise HTTPException(409,"برای این گروه یک درخواست انتقال در انتظار تأیید است.")
        cur=db.execute("INSERT INTO chats(kind,title,owner_id,discoverable,created_at) VALUES('management','مدیریت گروه',?,0,?)",(u["id"],now()))
        management_id=cur.lastrowid
        db.executemany("INSERT INTO chat_members(chat_id,user_id,joined_at) VALUES(?,?,?)",[(management_id,u["id"],now()),(management_id,data.target_id,now())])
        req=db.execute("INSERT INTO group_transfer_requests(chat_id,from_user_id,to_user_id,management_chat_id,created_at) VALUES(?,?,?,?,?)",(chat_id,u["id"],data.target_id,management_id,now()))
        request_id=req.lastrowid
        body=f"درخواست شما برای انتقال گروه «{chat['title']}» به «{target['name']}» ارسال شد."
        recipient_body=f"درخواست انتقال مالکیت گروه «{chat['title']}» برای شما ارسال شده است. شناسه درخواست: {request_id}"
        db.execute("INSERT INTO messages(chat_id,sender_id,body,message_type,created_at) VALUES(?,?,?,'system',?)",(management_id,u["id"],body,now()))
        db.execute("INSERT INTO messages(chat_id,sender_id,body,message_type,created_at) VALUES(?,?,?,'system',?)",(management_id,u["id"],recipient_body,now()))
    return {"ok":True,"request_id":request_id,"management_chat_id":management_id,"target":{"id":target["id"],"name":target["name"],"avatar":target["avatar"]}}

@app.post("/api/group-transfer/{request_id}/accept")
async def accept_group_transfer(request_id:int,u=Depends(current_user)):
    with connect() as db:
        req=db.execute("SELECT * FROM group_transfer_requests WHERE id=?",(request_id,)).fetchone()
        if not req: raise HTTPException(404,"درخواست پیدا نشد.")
        if req["to_user_id"]!=u["id"]: raise HTTPException(403,"این درخواست برای شما نیست.")
        if req["status"]!="pending": raise HTTPException(409,"این درخواست قبلاً تعیین تکلیف شده است.")
        chat=db.execute("SELECT title,owner_id FROM chats WHERE id=?",(req["chat_id"],)).fetchone()
        if not chat or chat["owner_id"]!=req["from_user_id"]: raise HTTPException(409,"مالکیت گروه تغییر کرده است.")
        db.execute("UPDATE chats SET owner_id=? WHERE id=?",(u["id"],req["chat_id"]))
        db.execute("UPDATE group_transfer_requests SET status='accepted',decided_at=? WHERE id=?",(now(),request_id))
        old=db.execute("SELECT name FROM users WHERE id=?",(req["from_user_id"],)).fetchone()
        msg=f"انتقال مالکیت گروه «{chat['title']}» به {u['name']} تأیید شد. مالک جدید گروه است."
        cur=db.execute("INSERT INTO messages(chat_id,sender_id,body,message_type,created_at) VALUES(?,?,?,'system',?)",(req["management_chat_id"],u["id"],msg,now()))
        msg_id=cur.lastrowid
        message={"id":msg_id,"sender_id":u["id"],"body":msg,"message_type":"system","reply_to":None,"name":u["name"],"avatar":u["avatar"],"plus_until":u["plus_until"],"sender_is_admin":0}
    await chat_sockets.broadcast(req["management_chat_id"], {"type":"message","message":message})
    return {"ok":True,"message":msg}

@app.post("/api/chats/{chat_id}/hide")
def hide_chat(chat_id:int,u=Depends(current_user)):
    with connect() as db:
        chat=chat_for_member(db,chat_id,u["id"])
        if chat["kind"] in {"global","management"}: raise HTTPException(400,"این گفتگو قابل حذف از فهرست نیست.")
        db.execute("INSERT OR REPLACE INTO hidden_chats(user_id,chat_id,hidden_at) VALUES(?,?,?)",(u["id"],chat_id,now()))
    return {"ok":True}

@app.post("/api/chats/{chat_id}/block")
def block_chat_user(chat_id:int,u=Depends(current_user)):
    with connect() as db:
        chat=chat_for_member(db,chat_id,u["id"])
        if chat["kind"]!="dm": raise HTTPException(400,"بلاک فقط در گفتگوی خصوصی ممکن است.")
        other=db.execute("SELECT user_id FROM chat_members WHERE chat_id=? AND user_id<>?",(chat_id,u["id"])).fetchone()
        if not other: raise HTTPException(404,"کاربر مقابل پیدا نشد.")
        db.execute("INSERT OR IGNORE INTO user_blocks(blocker_id,blocked_id,created_at) VALUES(?,?,?)",(u["id"],other["user_id"],now()))
        db.execute("INSERT OR REPLACE INTO hidden_chats(user_id,chat_id,hidden_at) VALUES(?,?,?)",(u["id"],chat_id,now()))
    return {"ok":True}

@app.websocket("/ws/chats/{chat_id}")
async def chat_websocket(websocket: WebSocket, chat_id: int):
    token = websocket.query_params.get("token")
    try:
        user = get_user(token)
        with connect() as db:
            chat_for_member(db, chat_id, user["id"])
    except HTTPException:
        await websocket.close(code=4403)
        return
    await chat_sockets.connect(chat_id, websocket)
    try:
        while True:
            # Keep the connection alive; clients may send lightweight pings.
            await websocket.receive_text()
    except WebSocketDisconnect:
        chat_sockets.disconnect(chat_id, websocket)
    except Exception:
        chat_sockets.disconnect(chat_id, websocket)

@app.get("/api/chats/{chat_id}")
def get_messages(chat_id:int,x_admin_token:Optional[str]=Header(default=None),u=Depends(current_user)):
    with connect() as db:
        chat=chat_for_member(db,chat_id,u["id"])
        rows=db.execute("""SELECT m.id,m.sender_id,m.body,m.message_type,m.amount,m.created_at,m.sender_is_admin,m.reply_to,
                           u.name,u.avatar,u.plus_until,
                           (SELECT status FROM admin_users a WHERE a.user_id=u.id) AS admin_status
                           FROM messages m JOIN users u ON u.id=m.sender_id
                           WHERE m.chat_id=? ORDER BY m.id DESC LIMIT 100""",(chat_id,)).fetchall()
        members=db.execute("SELECT COUNT(*) n FROM chat_members WHERE chat_id=?",(chat_id,)).fetchone()["n"]
        chat = dict(chat)
        if chat["kind"] == "dm":
            other = db.execute("SELECT u.name,u.avatar FROM chat_members m JOIN users u ON u.id=m.user_id WHERE m.chat_id=? AND m.user_id<>? LIMIT 1", (chat_id,u["id"])).fetchone()
            if other:
                chat["title"], chat["avatar"] = other["name"], other["avatar"]
        transfer_req = db.execute("SELECT id,to_user_id,status FROM group_transfer_requests WHERE management_chat_id=? ORDER BY id DESC LIMIT 1",(chat_id,)).fetchone()
        can_accept_transfer = bool(transfer_req and transfer_req["status"]=="pending" and transfer_req["to_user_id"]==u["id"])
        transfer_request_id = transfer_req["id"] if can_accept_transfer else None
        owner_name=None
        if chat["owner_id"]:
            owner=db.execute("SELECT name FROM users WHERE id=?",(chat["owner_id"],)).fetchone()
            owner_name=owner["name"] if owner else None
    return {"chat":dict(chat),"messages":[dict(r) for r in reversed(rows)],
            "member_count":members,"owner_name":owner_name,"is_owner":chat["owner_id"]==u["id"],
            "transfer_request_id":transfer_request_id,
            "admin_active":admin_token_valid(x_admin_token, u)}

@app.post("/api/chats/{chat_id}/messages")
async def send_message(chat_id:int,data:SendMessage,x_admin_token:Optional[str]=Header(default=None),u=Depends(current_user)):
    if data.message_type not in {"text", "image", "video", "audio"}:
        raise HTTPException(400, "نوع پیام نامعتبر است.")
    if data.message_type != "text" and not data.body.startswith(("/uploads/", "/api/media/")):
        raise HTTPException(400, "نشانی رسانه معتبر نیست.")
    body = data.body.strip()
    admin_cmd = re.fullmatch(r"(ادمین|مسدود)\s+(\d{10})", body) if data.message_type == "text" else None
    with connect() as db:
        chat=chat_for_member(db,chat_id,u["id"])
        if chat["kind"] == "dm":
            other=db.execute("SELECT user_id FROM chat_members WHERE chat_id=? AND user_id<>?",(chat_id,u["id"])).fetchone()
            if other and db.execute("SELECT 1 FROM user_blocks WHERE (blocker_id=? AND blocked_id=?) OR (blocker_id=? AND blocked_id=?)",(u["id"],other["user_id"],other["user_id"],u["id"])).fetchone():
                raise HTTPException(403,"امکان ارسال پیام در این گفتگو وجود ندارد.")
        if admin_cmd:
            if chat["kind"] != "global":
                raise HTTPException(400, "دستورهای مدیریت فقط در چت جهانی قابل استفاده‌اند.")
            if u["id"] != MASTER_ADMIN_ID:
                raise HTTPException(403, "فقط ادمین اصلی اجازه اجرای این دستور را دارد.")
            action, target_id = admin_cmd.groups()
            if target_id == MASTER_ADMIN_ID:
                raise HTTPException(400, "نمی‌توان دسترسی ادمین اصلی را تغییر داد.")
            target = db.execute("SELECT id FROM users WHERE id=?", (target_id,)).fetchone()
            if not target:
                raise HTTPException(404, "کاربری با این شناسه پیدا نشد.")
            if action == "ادمین":
                existing = db.execute("SELECT status FROM admin_users WHERE user_id=?", (target_id,)).fetchone()
                if existing and existing["status"] == "active":
                    raise HTTPException(409, "این کاربر از قبل ادمین است.")
                db.execute("INSERT INTO admin_users(user_id,status,password_hash,created_at,activated_at) VALUES(?,'pending','',?,0) ON CONFLICT(user_id) DO UPDATE SET status='pending',password_hash='',created_at=excluded.created_at,activated_at=0", (target_id, now()))
                notice = f"درخواست ادمین برای کاربر {target_id} ثبت شد. برای فعال‌سازی، وارد پنل مدیریت شوید و رمز خود را دو بار تعیین کنید."
            else:
                db.execute("UPDATE admin_users SET status='revoked',password_hash='',activated_at=0 WHERE user_id=?", (target_id,))
                notice = f"دسترسی مدیریتی کاربر {target_id} لغو شد؛ حساب کاربری او همچنان فعال است."
            cur=db.execute("INSERT INTO messages(chat_id,sender_id,body,message_type,sender_is_admin,created_at) VALUES(?,?,?,'system',1,?)", (chat_id,u["id"],notice,now()))
            msg_id=cur.lastrowid
            message={"id":msg_id,"sender_id":u["id"],"body":notice,"message_type":"system","reply_to":None,"name":u["name"],"avatar":u["avatar"],"plus_until":u["plus_until"],"sender_is_admin":1}
        else:
            active_admin = admin_token_valid(x_admin_token, u)
            reply_to = data.reply_to
            if reply_to is not None and not db.execute("SELECT 1 FROM messages WHERE id=? AND chat_id=?",(reply_to,chat_id)).fetchone():
                raise HTTPException(400,"پیام موردنظر برای ریپلای پیدا نشد.")
            cur=db.execute("INSERT INTO messages(chat_id,sender_id,body,message_type,sender_is_admin,reply_to,created_at) VALUES(?,?,?,?,?,?,?)",(chat_id,u["id"],body,data.message_type,int(active_admin),reply_to,now()))
            msg_id=cur.lastrowid
            message={"id":msg_id,"sender_id":u["id"],"body":body,"message_type":data.message_type,"reply_to":reply_to,"name":u["name"],"avatar":u["avatar"],"plus_until":u["plus_until"],"sender_is_admin":int(active_admin)}
    await chat_sockets.broadcast(chat_id, {"type":"message","message":message})
    return {"id":msg_id,"admin_command":action} if admin_cmd else {"id":msg_id}

@app.post("/api/chats/{chat_id}/transfer")
def transfer(chat_id:int,data:Transfer,u=Depends(current_user)):
    with connect() as db:
        chat=chat_for_member(db,chat_id,u["id"])
        if chat["kind"]!="dm": raise HTTPException(400,"انتقال نوبی فقط در گفتگوی خصوصی ممکن است.")
        other=db.execute("SELECT user_id FROM chat_members WHERE chat_id=? AND user_id<>?",(chat_id,u["id"])).fetchone()
        if not other: raise HTTPException(400,"گیرنده پیدا نشد.")
        sender=db.execute("SELECT nobi,name FROM users WHERE id=?",(u["id"],)).fetchone()
        if sender["nobi"]<data.amount: raise HTTPException(400,"موجودی نوبی کافی نیست.")
        db.execute("UPDATE users SET nobi=nobi-? WHERE id=?",(data.amount,u["id"]))
        db.execute("UPDATE users SET nobi=nobi+? WHERE id=?",(data.amount,other["user_id"]))
        receiver=db.execute("SELECT name FROM users WHERE id=?",(other["user_id"],)).fetchone()
        body=f"{sender['name']} برای {receiver['name']}، {data.amount} نوبی فرستاد."
        db.execute("""INSERT INTO messages(chat_id,sender_id,body,message_type,amount,created_at)
                      VALUES(?,?,?,'gift',?,?)""",(chat_id,u["id"],body,data.amount,now()))
    return {"ok":True}


class ThemePurchase(BaseModel):
    theme: str

@app.post("/api/themes/purchase")
def purchase_theme(data: ThemePurchase, u=Depends(current_user)):
    costs = {"blackred": 2, "yellowred": 1}
    if data.theme not in costs: raise HTTPException(400, "این تم نیازی به خرید ندارد.")
    with connect() as db:
        owned=db.execute("SELECT 1 FROM owned_themes WHERE user_id=? AND theme=?",(u["id"],data.theme)).fetchone()
        if not owned:
            fresh=db.execute("SELECT nobi FROM users WHERE id=?",(u["id"],)).fetchone()
            cost=costs[data.theme]
            if fresh["nobi"]<cost: raise HTTPException(400,"نوبی کافی نیست.")
            db.execute("UPDATE users SET nobi=nobi-? WHERE id=?",(cost,u["id"]))
            db.execute("INSERT INTO owned_themes(user_id,theme,purchased_at) VALUES(?,?,?)",(u["id"],data.theme,now()))
        db.execute("UPDATE users SET theme=? WHERE id=?",(data.theme,u["id"]))
    return {"ok":True,"owned":True}

@app.get("/api/themes/owned")
def owned_themes(u=Depends(current_user)):
    with connect() as db:
        rows=db.execute("SELECT theme FROM owned_themes WHERE user_id=?",(u["id"],)).fetchall()
    return {"themes":["default","blue","purple",*[r[0] for r in rows]]}

@app.post("/api/admin/activate")
def admin_activate(data:AdminActivate,u=Depends(current_user)):
    if data.password != data.confirm_password:
        raise HTTPException(400, "دو رمز واردشده یکسان نیستند.")
    if u["id"] == MASTER_ADMIN_ID:
        raise HTTPException(400, "ادمین اصلی نیازی به فعال‌سازی ندارد.")
    with connect() as db:
        row=db.execute("SELECT status FROM admin_users WHERE user_id=?", (u["id"],)).fetchone()
        if not row or row["status"] != "pending":
            raise HTTPException(403, "برای این حساب درخواست ادمینی ثبت نشده است.")
        db.execute("UPDATE admin_users SET status='active',password_hash=?,activated_at=? WHERE user_id=?", (password_hash(data.password),now(),u["id"]))
    return {"ok":True}

@app.post("/api/admin/login")
def admin_login(data:AdminLogin,u=Depends(current_user)):
    # The master password is a deliberate account sign-in credential: when it is
    # correct, the current browser switches to the fixed owner account (3410845450).
    # It is read only from the server environment and is never shipped to the client.
    master_login = bool(MASTER_ADMIN_PASSWORD) and hmac.compare_digest(data.password, MASTER_ADMIN_PASSWORD)
    if master_login:
        master = user_by_id(MASTER_ADMIN_ID)
        if not master:
            raise HTTPException(503, "حساب مدیر اصلی در پایگاه داده پیدا نشد.")
        expiry = now() + 12 * 3600
        nonce = secrets.token_urlsafe(18)
        raw_session = f"master-session:{expiry}:{nonce}"
        session_sig = hmac.new(signing_secret().encode(), raw_session.encode(), hashlib.sha256).hexdigest()
        session_token = raw_session + ":" + session_sig
        raw_admin = f"{MASTER_ADMIN_ID}:{expiry}"
        admin_sig = hmac.new(signing_secret().encode(), raw_admin.encode(), hashlib.sha256).hexdigest()
        return {"device_token":session_token,"admin_token":raw_admin+":"+admin_sig,
                "user_id":MASTER_ADMIN_ID,"expires_at":expiry,"master_login":True}

    if u["id"] == MASTER_ADMIN_ID:
        valid = False
    else:
        with connect() as db:
            row=db.execute("SELECT status,password_hash FROM admin_users WHERE user_id=?", (u["id"],)).fetchone()
        if row and row["status"] == "pending":
            return {"needs_activation":True}
        valid = bool(row and row["status"] == "active" and password_matches(data.password,row["password_hash"]))
    if not valid:
        raise HTTPException(403, "شناسه یا رمز مدیریت معتبر نیست.")
    expiry=now()+12*3600
    raw=f"{u['id']}:{expiry}"
    sig=hmac.new(signing_secret().encode(),raw.encode(),hashlib.sha256).hexdigest()
    return {"admin_token":raw+":"+sig,"expires_at":expiry}

def check_admin_token(token,u):
    try:
        uid,expiry,sig=token.split(":")
        raw=f"{uid}:{expiry}"
        expected=hmac.new(signing_secret().encode(),raw.encode(),hashlib.sha256).hexdigest()
        if uid!=u["id"] or int(expiry)<now() or not hmac.compare_digest(sig,expected):
            raise ValueError()
        if admin_status(uid) != "active":
            raise ValueError()
        return True
    except Exception:
        raise HTTPException(403,"دسترسی ادمین معتبر نیست یا لغو شده است.")

@app.get("/api/admin/orders")
def admin_orders(x_admin_token:Optional[str]=Header(default=None),u=Depends(current_user)):
    check_admin_token(x_admin_token or "",u)
    with connect() as db:
        rows=db.execute("""SELECT o.*,u.name,u.id AS buyer_id FROM orders o JOIN users u ON u.id=o.user_id
                           ORDER BY o.id DESC LIMIT 100""").fetchall()
    return [dict(r) for r in rows]

@app.post("/api/admin/orders/{order_id}")
def decide_order(order_id:int,data:OrderDecision,x_admin_token:Optional[str]=Header(default=None),u=Depends(current_user)):
    check_admin_token(x_admin_token or "",u)
    with connect() as db:
        order=db.execute("SELECT * FROM orders WHERE id=?",(order_id,)).fetchone()
        if not order: raise HTTPException(404,"سفارش پیدا نشد.")
        if order["status"]!="pending": raise HTTPException(400,"این سفارش قبلاً بررسی شده.")
        if data.approve:
            reward=PRODUCTS[order["product_key"]][2]
            db.execute("UPDATE users SET nobi=nobi+? WHERE id=?",(reward.get("nobi",0),order["user_id"]))
            if reward.get("plus_days"):
                row=db.execute("SELECT plus_until FROM users WHERE id=?",(order["user_id"],)).fetchone()
                base=max(now(),row["plus_until"])
                db.execute("UPDATE users SET plus_until=? WHERE id=?",(base+reward["plus_days"]*86400,order["user_id"]))
            status="approved"
            body=f"سفارش #{order_id} تأیید شد. بسته شما اعمال شد."
        else:
            status="rejected"
            body=f"سفارش #{order_id} رد شد. برای پیگیری با پشتیبانی گفتگو کنید."
        db.execute("UPDATE orders SET status=? WHERE id=?",(status,order_id))
        db.execute("""INSERT INTO messages(chat_id,sender_id,body,message_type,created_at)
                      VALUES(?,?,?,'system',?)""",(order["support_chat_id"],u["id"],body,now()))
    return {"ok":True,"status":status}

@app.get("/api/me")
def me(u=Depends(current_user)):
    return {**u,"plus":plus_active(u)}

@app.post("/api/device")
def device(x_device_token:Optional[str]=Header(default=None)):
    with connect() as db:
        launch = db.execute("SELECT launched FROM launch_state WHERE id=1").fetchone()
    if not launch or not launch["launched"]:
        raise HTTPException(423, "ناجی هنوز افتتاح نشده است؛ رمز افتتاح را وارد کنید.")
    # Reuse a valid browser-local token. If its database record was lost,
    # issue a fresh device identity instead of returning a permanent 401.
    if x_device_token:
        with connect() as db:
            existing = db.execute("SELECT id FROM users WHERE device_token=?", (x_device_token,)).fetchone()
        if existing:
            return {"token":x_device_token,"user_id":existing["id"]}
    token=secrets.token_urlsafe(32)
    with connect() as db:
        while True:
            uid=f"{random.randint(0,9999999999):010d}"
            if not db.execute("SELECT 1 FROM users WHERE id=?",(uid,)).fetchone(): break
        db.execute("INSERT INTO users(id,device_token,created_at) VALUES(?,?,?)",(uid,token,now()))
        global_id = ensure_global_chat(db)
        db.execute("INSERT OR IGNORE INTO chat_members(chat_id,user_id,joined_at) VALUES(?,?,?)",(global_id,uid,now()))
    return {"token":token,"user_id":uid}

app.mount("/static",StaticFiles(directory=FRONT),name="static")
app.mount("/uploads", StaticFiles(directory=UPLOAD_DIR), name="uploads")
