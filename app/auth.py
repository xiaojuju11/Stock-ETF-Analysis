"""Local accounts are independent of restorable market snapshots."""

import hashlib
import secrets
import sqlite3
import time
from contextlib import contextmanager
from typing import Literal

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field, SecretStr

from . import db
from .security import private_dir

router = APIRouter(prefix="/api")
hasher = PasswordHasher()
TTL = 8 * 3600


@contextmanager
def accounts():
    con = sqlite3.connect(private_dir(db.db_path()) / "accounts.db", timeout=10)
    con.row_factory = sqlite3.Row
    try:
        with con:
            yield con
    finally:
        con.close()


def init():
    with accounts() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS users(
            id INTEGER PRIMARY KEY, username TEXT UNIQUE COLLATE NOCASE,
            password_hash TEXT NOT NULL, role TEXT NOT NULL, active INTEGER DEFAULT 1);
        CREATE TABLE IF NOT EXISTS sessions(
            digest TEXT PRIMARY KEY, uid INTEGER, expires INTEGER);
        CREATE TABLE IF NOT EXISTS failures(at INTEGER);
        CREATE TABLE IF NOT EXISTS audit_logs(
            id INTEGER PRIMARY KEY, at TEXT NOT NULL, actor TEXT NOT NULL,
            role TEXT, action TEXT NOT NULL, target TEXT, outcome TEXT NOT NULL, detail TEXT);
        """)


def audit(actor, role, action, target="", outcome="成功", detail="", con=None):
    """Record a security or management event in the independent accounts database."""
    entry = (
        db.stamp(),
        str(actor or "unknown")[:64],
        str(role or "")[:16],
        str(action)[:32],
        str(target or "")[:120],
        str(outcome)[:16],
        str(detail or "")[:240],
    )
    sql = (
        "INSERT INTO audit_logs(at,actor,role,action,target,outcome,detail) "
        "VALUES(?,?,?,?,?,?,?)"
    )
    try:
        if con is not None:
            con.execute(sql, entry)
            return
        with accounts() as owned:
            owned.execute("""
            CREATE TABLE IF NOT EXISTS audit_logs(
                id INTEGER PRIMARY KEY, at TEXT NOT NULL, actor TEXT NOT NULL,
                role TEXT, action TEXT NOT NULL, target TEXT, outcome TEXT NOT NULL, detail TEXT)
            """)
            owned.execute(sql, entry)
            owned.execute(
                "DELETE FROM audit_logs WHERE id NOT IN "
                "(SELECT id FROM audit_logs ORDER BY id DESC LIMIT 1000)"
            )
    except sqlite3.Error:
        pass


def list_audit(limit=50, action=""):
    safe_limit = max(1, min(int(limit), 200))
    with accounts() as con:
        con.execute("""
        CREATE TABLE IF NOT EXISTS audit_logs(
            id INTEGER PRIMARY KEY, at TEXT NOT NULL, actor TEXT NOT NULL,
            role TEXT, action TEXT NOT NULL, target TEXT, outcome TEXT NOT NULL, detail TEXT)
        """)
        if action:
            rows = con.execute(
                "SELECT * FROM audit_logs WHERE action=? ORDER BY id DESC LIMIT ?",
                (action.strip(), safe_limit),
            ).fetchall()
        else:
            rows = con.execute(
                "SELECT * FROM audit_logs ORDER BY id DESC LIMIT ?",
                (safe_limit,),
            ).fetchall()
        return [dict(r) for r in rows]


def cookie(request):
    return f"__Host-etf-{request.url.port or 443}"


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def lookup(request: Request):
    token = request.cookies.get(cookie(request))
    if not token:
        return None
    with accounts() as con:
        row = con.execute("""SELECT id,username,role FROM sessions JOIN users ON uid=id
            WHERE digest=? AND expires>? AND active=1""", (digest(token),time.time())).fetchone()
        return dict(row) if row else None


def current(request: Request):
    user = lookup(request)
    if user is None:
        raise HTTPException(401, "请先登录")
    return user


def admin(user=Depends(current)):
    if user["role"] != "admin":
        raise HTTPException(403, "此操作仅限管理员")
    return user


class Credentials(BaseModel):
    username: str = Field(pattern=r"^[\w.-]{2,32}$")
    password: SecretStr = Field(min_length=8, max_length=128)


class NewUser(Credentials):
    role: Literal["admin", "user"] = "user"


class Access(BaseModel):
    active: bool
    role: Literal["admin", "user"]


class PasswordChange(BaseModel):
    current_password: SecretStr = Field(min_length=1, max_length=128)
    new_password: SecretStr = Field(min_length=8, max_length=128)


def insert_user(con, body, role):
    password = body.password.get_secret_value()
    if len(password.strip()) < 8:
        raise HTTPException(422, "密码去除首尾空格后至少 8 位")
    try:
        return con.execute("INSERT INTO users(username,password_hash,role) VALUES(?,?,?)",
                    (body.username, hasher.hash(password), role)).lastrowid
    except sqlite3.IntegrityError as exc:
        raise HTTPException(409, "用户名已存在") from exc


def sign_in(request, response, con, uid):
    token = secrets.token_urlsafe(32)
    con.execute("DELETE FROM sessions WHERE expires<=? OR digest=?",
                (time.time(),digest(request.cookies.get(cookie(request),""))))
    con.execute("INSERT INTO sessions VALUES(?,?,?)",(digest(token),uid,int(time.time())+TTL))
    response.set_cookie(cookie(request),token,secure=True,httponly=True,samesite="strict",max_age=TTL)
    return dict(con.execute("SELECT id,username,role FROM users WHERE id=?", (uid,)).fetchone())


@router.get("/session")
def session(request: Request):
    with accounts() as con:
        setup = not con.execute("SELECT 1 FROM users LIMIT 1").fetchone()
    return {"app":"stock-etf", "setup":setup, "user":lookup(request)}


@router.post("/setup")
def setup(body: Credentials, request: Request, response: Response):
    with accounts() as con:
        con.execute("BEGIN IMMEDIATE")
        if con.execute("SELECT 1 FROM users LIMIT 1").fetchone():
            raise HTTPException(409, "管理员已创建，请刷新登录")
        user = sign_in(request, response, con, insert_user(con, body, "admin"))
        audit(user["username"], "admin", "初始化管理员", user["username"], con=con)
        return user


@router.post("/login")
def login(body: Credentials, request: Request, response: Response):
    with accounts() as con:
        con.execute("DELETE FROM failures WHERE at<?", (time.time() - 60,))
        if con.execute("SELECT COUNT(*) FROM failures").fetchone()[0] >= 8:
            audit(body.username, "", "登录", body.username, "拒绝", "触发失败次数限流", con=con)
            raise HTTPException(429, "登录尝试过多，请稍后再试")
        row = con.execute("SELECT * FROM users WHERE username=? AND active=1", (body.username,)).fetchone()
        if row:
            try:
                hasher.verify(row["password_hash"], body.password.get_secret_value())
                user = sign_in(request, response, con, row["id"])
                audit(user["username"], user["role"], "登录", user["username"], con=con)
                return user
            except VerifyMismatchError:
                pass
        con.execute("INSERT INTO failures VALUES(?)", (time.time(),))
        audit(body.username, "", "登录", body.username, "失败", "用户名或密码有误，或账号已停用", con=con)
    raise HTTPException(401, "用户名或密码有误，或账号已停用")


@router.post("/logout")
def logout(request: Request, response: Response):
    user = lookup(request)
    with accounts() as con:
        con.execute("DELETE FROM sessions WHERE digest=?", (digest(request.cookies.get(cookie(request), "")),))
        if user:
            audit(user["username"], user["role"], "退出登录", user["username"], con=con)
    response.delete_cookie(cookie(request), path="/", secure=True, httponly=True, samesite="strict")
    return {"ok": True}


@router.post("/password")
def change_password(
    body: PasswordChange,
    request: Request,
    response: Response,
    actor=Depends(current),
):
    new_pw = body.new_password.get_secret_value()
    cur_pw = body.current_password.get_secret_value()
    if len(new_pw.strip()) < 8:
        raise HTTPException(422, "新密码去除首尾空格后至少 8 位")
    if new_pw == cur_pw:
        raise HTTPException(422, "新密码不能与原密码相同")
    with accounts() as con:
        con.execute("BEGIN IMMEDIATE")
        row = con.execute(
            "SELECT id,password_hash FROM users WHERE id=? AND active=1", (actor["id"],)
        ).fetchone()
        if not row:
            raise HTTPException(403, "账号已停用，请重新登录")
        try:
            hasher.verify(row["password_hash"], cur_pw)
        except VerifyMismatchError as exc:
            audit(actor["username"], actor["role"], "修改密码", actor["username"], "失败", "原密码错误", con=con)
            raise HTTPException(401, "原密码不正确") from exc
        con.execute(
            "UPDATE users SET password_hash=? WHERE id=?",
            (hasher.hash(new_pw), actor["id"]),
        )
        con.execute("DELETE FROM sessions WHERE uid=?", (actor["id"],))
        user = sign_in(request, response, con, actor["id"])
        audit(actor["username"], actor["role"], "修改密码", actor["username"], "成功", "已更新并重置其他会话", con=con)
        return user


@router.get("/users")
def users(actor=Depends(admin)):
    with accounts() as con:
        return [dict(row) for row in con.execute("SELECT id,username,role,active FROM users ORDER BY id")]


@router.post("/users")
def create_user(body: NewUser, actor=Depends(admin)):
    with accounts() as con:
        uid = insert_user(con, body, body.role)
        audit(actor["username"], actor["role"], "创建用户", body.username, detail=f"角色={body.role}", con=con)
        return {"id": uid}


@router.put("/users/{uid}")
def change_access(uid: int, body: Access, actor=Depends(admin)):
    if actor["id"] == uid:
        raise HTTPException(409, "不能修改自己的权限")
    with accounts() as con:
        con.execute("BEGIN IMMEDIATE")
        if not con.execute("SELECT 1 FROM users WHERE id=? AND active AND role='admin'", (actor["id"],)).fetchone():
            raise HTTPException(403, "权限已变更，请重新登录")
        target = con.execute("SELECT username FROM users WHERE id=?", (uid,)).fetchone()
        if not target:
            raise HTTPException(404, "账号不存在")
        con.execute("UPDATE users SET role=?,active=? WHERE id=?", (body.role, body.active, uid))
        con.execute("DELETE FROM sessions WHERE uid=?", (uid,))
        audit(
            actor["username"],
            actor["role"],
            "变更权限",
            target["username"],
            detail=f"角色={body.role}，状态={'启用' if body.active else '停用'}",
            con=con,
        )
    return body


@router.get("/audit")
def get_audit(limit: int = 60, action: str = "", actor=Depends(admin)):
    return list_audit(limit=limit, action=action)
