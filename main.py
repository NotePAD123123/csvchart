from fastapi import FastAPI, Form, Depends, HTTPException
from fastapi.responses import StreamingResponse, FileResponse
from fastapi.security import HTTPBearer
from fastapi.staticfiles import StaticFiles
import matplotlib.pyplot as plt
import pandas as pd
import io
import jwt
import hashlib
from datetime import datetime

app = FastAPI()
app.mount("/static", StaticFiles(directory="static"), name="static")

security = HTTPBearer()

# In-memory users
users = {}

def hash_pw(pw): return hashlib.sha256(pw.encode()).hexdigest()

@app.post("/signup")
async def signup(email: str = Form(), password: str = Form()):
    if email in users:
        return {"error": "User exists"}
    users[email] = {
        "password_hash": hash_pw(password),
        "plan": "free",
        "usage_today": 0,
        "usage_date": "2025-01-01"
    }
    token = jwt.encode({"email": email}, "supersecret", algorithm="HS256")
    return {"message": "Signed up!", "token": token}

@app.post("/login")
async def login(email: str = Form(), password: str = Form()):
    user = users.get(email)
    if not user or user["password_hash"] != hash_pw(password):
        raise HTTPException(401, "Wrong email/password")
    token = jwt.encode({"email": email}, "supersecret", algorithm="HS256")
    return {"message": "Logged in!", "token": token}

def get_user(token: str = Depends(security)):
    try:
        payload = jwt.decode(token.credentials, "supersecret", algorithms=["HS256"])
        return users[payload["email"]]
    except:
        raise HTTPException(401, "Invalid token")

@app.post("/chart")
async def create_chart(
    csv_data: str = Form(),
    chart_type: str = Form("bar"),
    user = Depends(get_user)
):
    today = str(datetime.utcnow().date())
    if user["usage_date"] != today:
        user["usage_today"] = 0
        user["usage_date"] = today

    limit = 10 if user["plan"] == "free" else 1000
    if user["usage_today"] >= limit:
        raise HTTPException(402, "Upgrade to Pro: $5/month")

    user["usage_today"] += 1

    df = pd.read_csv(io.StringIO(csv_data))
    plt.figure(figsize=(8, 6))
    
    if chart_type == "bar":
        df.plot(kind="bar", x=df.columns[0], y=df.columns[1:])
    elif chart_type == "line":
        df.plot(kind="line", x=df.columns[0], y=df.columns[1:])
    elif chart_type == "pie":
        plt.pie(df.iloc[:, 1], labels=df.iloc[:, 0], autopct='%1.1f%%')

    plt.title("Your Chart")
    buf = io.BytesIO()
    plt.savefig(buf, format="png", bbox_inches="tight")
    buf.seek(0)
    plt.close()
    return StreamingResponse(buf, media_type="image/png")

@app.get("/")
async def home():
    return FileResponse("static/index.html")