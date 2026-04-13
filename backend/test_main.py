from fastapi.testclient import TestClient
from main import app
from database import Base, engine, get_db
import pytest
import uuid

# Create tables in main DB (or could override with memory DB)
Base.metadata.create_all(bind=engine)
client = TestClient(app)

def test_register():
    test_email = f"test_{uuid.uuid4()}@example.com"
    response = client.post(
        "/api/auth/register",
        json={"email": test_email, "password": "fastapi_test_password"}
    )
    assert response.status_code == 200
    assert response.json()["email"] == test_email

def test_login_and_create_task():
    test_email = f"test_{uuid.uuid4()}@example.com"
    password = "fastapi_test_password"
    
    # 1. Register
    client.post("/api/auth/register", json={"email": test_email, "password": password})
    
    # 2. Login
    login_resp = client.post("/api/auth/token", data={"username": test_email, "password": password})
    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]
    
    # 3. Create Task
    headers = {"Authorization": f"Bearer {token}"}
    task_resp = client.post(
        "/api/tasks/", 
        headers=headers,
        json={"title": "Test Task", "completed": False}
    )
    assert task_resp.status_code == 200
    assert task_resp.json()["title"] == "Test Task"

def test_chat_without_auth():
    response = client.post(
        "/api/ai/chat",
        json={"message": "Hello AI"}
    )
    # Auth is required
    assert response.status_code == 401
