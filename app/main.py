from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import Depends, FastAPI, Form, HTTPException, Request, status
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlmodel import Session, select

from app.auth import (
    SESSION_COOKIE,
    authenticate_user,
    create_session_token,
    get_current_user,
    get_current_user_or_none,
    hash_password,
    verify_password,
)
from app.database import get_session, init_db
from app.models import Category, Rule, User
from app.seed import seed_data

app = FastAPI(title="Boundary")

templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))

VN_TZ = timezone(timedelta(hours=7))


def vn_datetime(dt: datetime) -> str:
    return dt.replace(tzinfo=timezone.utc).astimezone(VN_TZ).strftime("%d/%m/%Y %H:%M")


templates.env.filters["vn_datetime"] = vn_datetime


@app.on_event("startup")
def on_startup():
    init_db()
    seed_data()


@app.get("/", response_class=HTMLResponse)
def index(request: Request, user: User | None = Depends(get_current_user_or_none)):
    if not user:
        return RedirectResponse(url="/login", status_code=status.HTTP_302_FOUND)
    return RedirectResponse(url="/home", status_code=status.HTTP_302_FOUND)


@app.get("/login", response_class=HTMLResponse)
def login_page(request: Request, user: User | None = Depends(get_current_user_or_none)):
    if user:
        return RedirectResponse(url="/home", status_code=status.HTTP_302_FOUND)
    return templates.TemplateResponse("login.html", {"request": request, "error": None})


@app.post("/login")
def login(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_session),
):
    user = authenticate_user(username.strip().lower(), password, db)
    if not user:
        return templates.TemplateResponse(
            "login.html",
            {"request": request, "error": "Sai tên đăng nhập hoặc mật khẩu"},
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    token = create_session_token(user.username)
    response = RedirectResponse(url="/home", status_code=status.HTTP_302_FOUND)
    response.set_cookie(
        key=SESSION_COOKIE,
        value=token,
        max_age=60 * 60 * 24 * 30,
        httponly=True,
        samesite="lax",
    )
    return response


@app.get("/logout")
def logout():
    response = RedirectResponse(url="/login", status_code=status.HTTP_302_FOUND)
    response.delete_cookie(SESSION_COOKIE)
    return response


@app.get("/account", response_class=HTMLResponse)
def account_page(
    request: Request,
    user: User = Depends(get_current_user),
):
    return templates.TemplateResponse(
        "account.html",
        {"request": request, "user": user},
    )


@app.get("/home", response_class=HTMLResponse)
def home(
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_session),
):
    categories = db.exec(select(Category).order_by(Category.sort_order)).all()
    rules = db.exec(select(Rule)).all()

    grouped = []
    for cat in categories:
        cat_rules = [r for r in rules if r.category_id == cat.id]
        grouped.append((cat, cat_rules))

    return templates.TemplateResponse(
        "index.html",
        {"request": request, "user": user, "grouped": grouped},
    )


@app.post("/api/rules")
def create_rule(
    request: Request,
    category_id: int = Form(...),
    title: str = Form(...),
    description: str = Form(""),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_session),
):
    cat = db.get(Category, category_id)
    if not cat:
        raise HTTPException(status_code=404, detail="Nhóm không tồn tại")
    rule = Rule(
        category_id=category_id,
        title=title.strip(),
        description=description.strip(),
        created_by=user.username,
        created_at=datetime.now(timezone.utc),
    )
    db.add(rule)
    db.commit()
    db.refresh(rule)
    return JSONResponse(
        {"id": rule.id, "message": "Đã thêm quy định mới"},
        status_code=status.HTTP_201_CREATED,
    )


@app.put("/api/rules/{rule_id}")
def update_rule(
    rule_id: int,
    request: Request,
    title: str = Form(...),
    description: str = Form(""),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_session),
):
    rule = db.get(Rule, rule_id)
    if not rule:
        raise HTTPException(status_code=404, detail="Quy định không tồn tại")
    rule.title = title.strip()
    rule.description = description.strip()
    rule.updated_by = user.username
    rule.updated_at = datetime.now(timezone.utc)
    db.add(rule)
    db.commit()
    return JSONResponse({"message": "Đã cập nhật quy định"})


@app.put("/api/change-username")
def change_username(
    new_username: str = Form(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_session),
):
    new_username = new_username.strip().lower()
    if not new_username or len(new_username) < 2:
        return JSONResponse(
            {"error": "Username phải có ít nhất 2 ký tự"},
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    if new_username == user.username:
        return JSONResponse(
            {"error": "Username mới trùng với username hiện tại"},
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    existing = db.exec(select(User).where(User.username == new_username)).first()
    if existing:
        return JSONResponse(
            {"error": "Username này đã được sử dụng"},
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    old_username = user.username
    user.username = new_username
    rules = db.exec(select(Rule)).all()
    for rule in rules:
        if rule.created_by == old_username:
            rule.created_by = new_username
        if rule.updated_by == old_username:
            rule.updated_by = new_username
        if rule.vote_1_by == old_username:
            rule.vote_1_by = new_username
        if rule.vote_2_by == old_username:
            rule.vote_2_by = new_username
        if rule.feedback_by == old_username:
            rule.feedback_by = new_username
        db.add(rule)
    db.add(user)
    db.commit()
    token = create_session_token(new_username)
    resp = JSONResponse({"message": "Đã đổi username thành công"})
    resp.set_cookie(
        key=SESSION_COOKIE,
        value=token,
        max_age=60 * 60 * 24 * 30,
        httponly=True,
        samesite="lax",
    )
    return resp


@app.put("/api/change-email")
def change_email(
    new_email: str = Form(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_session),
):
    new_email = new_email.strip().lower()
    if not new_email or "@" not in new_email:
        return JSONResponse(
            {"error": "Email không hợp lệ"},
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    if new_email == user.email:
        return JSONResponse(
            {"error": "Email mới trùng với email hiện tại"},
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    other = db.exec(select(User).where(User.email == new_email)).first()
    if other and other.id != user.id:
        return JSONResponse(
            {"error": "Email này đã được sử dụng"},
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    user.email = new_email
    db.add(user)
    db.commit()
    return JSONResponse({"message": "Đã cập nhật email thành công"})


@app.put("/api/change-password")
def change_password(
    current_password: str = Form(...),
    new_password: str = Form(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_session),
):
    if not verify_password(current_password, user.hashed_password):
        return JSONResponse(
            {"error": "Mật khẩu hiện tại không đúng"},
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    if len(new_password) < 4:
        return JSONResponse(
            {"error": "Mật khẩu mới phải có ít nhất 4 ký tự"},
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    user.hashed_password = hash_password(new_password)
    db.add(user)
    db.commit()
    return JSONResponse({"message": "Đã đổi mật khẩu thành công"})


@app.put("/api/rules/{rule_id}/approve")
def approve_rule(
    rule_id: int,
    action: str = Form(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_session),
):
    rule = db.get(Rule, rule_id)
    if not rule:
        raise HTTPException(status_code=404, detail="Quy định không tồn tại")
    if action not in ("approved", "rejected"):
        return JSONResponse(
            {"error": "Hành động không hợp lệ"},
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    now = datetime.now(timezone.utc)
    if rule.vote_1_by == user.username:
        rule.vote_1 = action
        rule.vote_1_at = now
    elif rule.vote_2_by == user.username:
        rule.vote_2 = action
        rule.vote_2_at = now
    elif rule.vote_1_by is None:
        rule.vote_1_by = user.username
        rule.vote_1 = action
        rule.vote_1_at = now
    elif rule.vote_2_by is None:
        rule.vote_2_by = user.username
        rule.vote_2 = action
        rule.vote_2_at = now
    db.add(rule)
    db.commit()
    labels = {"approved": "Đã đồng ý", "rejected": "Đã từ chối"}
    return JSONResponse({"message": labels[action], "status": rule.overall_status(), "count": rule.approve_count()})


@app.put("/api/rules/{rule_id}/feedback")
def feedback_rule(
    rule_id: int,
    feedback: str = Form(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_session),
):
    rule = db.get(Rule, rule_id)
    if not rule:
        raise HTTPException(status_code=404, detail="Quy định không tồn tại")
    rule.feedback = feedback.strip()
    rule.feedback_by = user.username
    rule.feedback_at = datetime.now(timezone.utc)
    db.add(rule)
    db.commit()
    return JSONResponse({"message": "Đã gửi góp ý"})


@app.post("/api/categories")
def create_category(
    name: str = Form(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_session),
):
    name = name.strip()
    if not name:
        return JSONResponse(
            {"error": "Tên chủ đề không được để trống"},
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    existing = db.exec(select(Category).where(Category.name == name)).first()
    if existing:
        return JSONResponse(
            {"error": "Chủ đề này đã tồn tại"},
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    max_order = db.exec(select(Category.sort_order).order_by(Category.sort_order.desc())).first()
    cat = Category(name=name, sort_order=(max_order or 0) + 1)
    db.add(cat)
    db.commit()
    db.refresh(cat)
    return JSONResponse(
        {"id": cat.id, "message": "Đã thêm chủ đề mới"},
        status_code=status.HTTP_201_CREATED,
    )


@app.delete("/api/rules/{rule_id}")
def delete_rule(
    rule_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_session),
):
    rule = db.get(Rule, rule_id)
    if not rule:
        raise HTTPException(status_code=404, detail="Quy định không tồn tại")
    db.delete(rule)
    db.commit()
    return JSONResponse({"message": "Đã xóa quy định"})


@app.exception_handler(401)
async def unauthorized_handler(request: Request, exc: HTTPException):
    return RedirectResponse(url="/login", status_code=status.HTTP_302_FOUND)
