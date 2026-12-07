from sqlalchemy import create_engine
from typing import Annotated
from sqlalchemy.orm import sessionmaker, DeclarativeBase, Session
from fastapi import Depends
from dotenv import load_dotenv
import os

load_dotenv()

db_url = os.getenv("DATABASE_URL")
if not db_url:
    raise RuntimeError("DATABASE_URL not set")

db_url = db_url.replace("postgresql://", "postgresql+psycopg://", 1)  # Ensure correct dialect for psycopg
engine = create_engine(db_url)

class Base(DeclarativeBase):
    pass

SessionLocal = sessionmaker(autoflush=False, bind=engine)

def get_db():
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()
        
DBsession = Annotated[Session, Depends(get_db)]