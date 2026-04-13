from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from database import engine, get_db
import models, schemas, auth
from datetime import timedelta
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

# Create tables
models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="Smart Student Assistant")

# CORS for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.post("/api/auth/register", response_model=schemas.User)
def register(user: schemas.UserCreate, db: Session = Depends(get_db)):
    db_user = db.query(models.User).filter(models.User.email == user.email).first()
    if db_user:
        raise HTTPException(status_code=400, detail="Email already registered")
    hashed_password = auth.get_password_hash(user.password)
    new_user = models.User(email=user.email, hashed_password=hashed_password)
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return new_user

@app.post("/api/auth/token", response_model=schemas.Token)
def login_for_access_token(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = db.query(models.User).filter(models.User.email == form_data.username).first()
    if not user or not auth.verify_password(form_data.password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Incorrect email or password")
    
    access_token_expires = timedelta(minutes=auth.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = auth.create_access_token(
        data={"sub": user.email}, expires_delta=access_token_expires
    )
    return {"access_token": access_token, "token_type": "bearer"}

@app.get("/api/users/me", response_model=schemas.User)
def read_users_me(current_user: models.User = Depends(auth.get_current_user)):
    return current_user

@app.post("/api/tasks/", response_model=schemas.Task)
def create_task(task: schemas.TaskCreate, db: Session = Depends(get_db), current_user: models.User = Depends(auth.get_current_user)):
    db_task = models.Task(**task.model_dump(), owner_id=current_user.id)
    db.add(db_task)
    db.commit()
    db.refresh(db_task)
    return db_task

@app.get("/api/tasks/", response_model=list[schemas.Task])
def read_tasks(skip: int = 0, limit: int = 100, db: Session = Depends(get_db), current_user: models.User = Depends(auth.get_current_user)):
    tasks = db.query(models.Task).filter(models.Task.owner_id == current_user.id).offset(skip).limit(limit).all()
    return tasks

@app.put("/api/tasks/{task_id}", response_model=schemas.Task)
def update_task(task_id: int, completed: bool, db: Session = Depends(get_db), current_user: models.User = Depends(auth.get_current_user)):
    db_task = db.query(models.Task).filter(models.Task.id == task_id, models.Task.owner_id == current_user.id).first()
    if not db_task:
        raise HTTPException(status_code=404, detail="Task not found")
    db_task.completed = completed
    db.commit()
    db.refresh(db_task)
    return db_task

@app.delete("/api/tasks/{task_id}")
def delete_task(task_id: int, db: Session = Depends(get_db), current_user: models.User = Depends(auth.get_current_user)):
    db_task = db.query(models.Task).filter(models.Task.id == task_id, models.Task.owner_id == current_user.id).first()
    if not db_task:
        raise HTTPException(status_code=404, detail="Task not found")
    db.delete(db_task)
    db.commit()
    return {"detail": "Task deleted"}

from pydantic import BaseModel
from fastapi import Request, File, UploadFile
import uuid

class ChatRequest(BaseModel):
    message: str

@app.post("/api/ai/chat")
def ai_chat(req: ChatRequest, request: Request, current_user: models.User = Depends(auth.get_current_user)):
    gemini_api_key = request.headers.get("x-gemini-key") or os.environ.get("GEMINI_API_KEY")
    
    if not gemini_api_key:
        msg = req.message.lower()
        if "math" in msg or "+" in msg or "=" in msg:
            return {"response": "Math logic: Based on typical algebraic rules, isolate the variable to solve. However, please set your Gemini API Key in Settings for a highly accurate calculation."}
        if "science" in msg or "chemistry" in msg:
            return {"response": "Science context: Remember that molarity is moles/liter. Add your API key in Settings so I can help calculate the exact formula for your lab!"}
        if "history" in msg:
            return {"response": "Historical context: Always look at primary vs secondary sources. (Set your Gemini API Key for exact dates and essay help)."}
        
        return {"response": f"I received: '{req.message}'. Please click 'Settings' in the top right to save your Gemini API Key for accurate, real answers!"}
    
    try:
        import google.generativeai as genai
        genai.configure(api_key=gemini_api_key)
        model = genai.GenerativeModel('gemini-pro')
        response = model.generate_content("You are a helpful smart student assistant. " + req.message)
        return {"response": response.text}
    except Exception as e:
        return {"response": f"AI Error: {str(e)}. Please check if your Gemini API key is correct in Settings."}

@app.post("/api/notes/upload")
async def upload_note(request: Request, file: UploadFile = File(...), current_user: models.User = Depends(auth.get_current_user), db: Session = Depends(get_db)):
    # 1. Google Cloud Storage Logic
    bucket_name = os.environ.get("GCS_BUCKET_NAME", "smart-assistant-notes-bucket")
    contents = await file.read()
    gcs_uri = ""
    status_msg = ""
    
    try:
        from google.cloud import storage
        storage_client = storage.Client()
        bucket = storage_client.bucket(bucket_name)
        blob_name = f"user_{current_user.id}/{uuid.uuid4()}_{file.filename}"
        blob = bucket.blob(blob_name)
        blob.upload_from_string(contents, content_type=file.content_type)
        gcs_uri = f"gs://{bucket_name}/{blob_name}"
        status_msg = f"Uploaded to Google Cloud Storage ({gcs_uri})"
    except Exception as e:
        # Fallback to local storage if GCP is not configured on this machine
        os.makedirs("../local_storage", exist_ok=True)
        local_path = f"../local_storage/{uuid.uuid4()}_{file.filename}"
        with open(local_path, "wb") as f:
            f.write(contents)
        gcs_uri = local_path
        status_msg = f"Fallback: Uploaded locally to {local_path} (GCP not configured)"
        
    # 2. AI Summarization Logic
    gemini_api_key = request.headers.get("x-gemini-key") or os.environ.get("GEMINI_API_KEY")
    summary = "No AI key provided for summary."
    if gemini_api_key:
        try:
            import google.generativeai as genai
            genai.configure(api_key=gemini_api_key)
            model = genai.GenerativeModel('gemini-pro')
            # Extract first 1000 chars for a simple summary (to handle non-pdf text files quickly)
            text_preview = contents[:1000].decode('utf-8', errors='ignore')
            resp = model.generate_content(f"Summarize this student note briefly:\n\n{text_preview}")
            summary = resp.text
        except Exception as ai_e:
            summary = f"AI Error evaluating file: {str(ai_e)}"
            
    # Optional: Save to Database
    db_note = models.Note(title=file.filename, gcs_path=gcs_uri, content_summary=summary, owner_id=current_user.id)
    db.add(db_note)
    db.commit()

    return {"filename": file.filename, "message": status_msg, "summary": summary}

import os
frontend_path = os.path.join(os.path.dirname(__file__), "..", "frontend")
app.mount("/", StaticFiles(directory=frontend_path, html=True), name="frontend")
