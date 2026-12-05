from dotenv import load_dotenv
from openai import OpenAI
from .schema import Query, UserCreate, UserQuery
from functools import lru_cache
from fastapi import Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from .models import User, Queries


load_dotenv()


# AI services 
class AIService:
    def __init__(self, client: OpenAI):
        self.client = client
    
    def answer(self, body: Query) -> dict:
        response = self.client.responses.create(
            model="gpt-6.2-astra",
            reasoning={"effort": "low"},
            input=[{"role": "user", "content": body}]
        )
        return {"answer": response.output_text}


@lru_cache
def get_openai_client() -> OpenAI:
    return OpenAI()

def get_ai_service(client: OpenAI = Depends(get_openai_client)) -> AIService:
    return AIService(client)

# user services
def add_user_db(user_data: UserCreate, db: Session):
    name = user_data.name
    email = user_data.email

    user = User(name=name, email=email)
    try:
        db.add(user)
        db.commit()
        db.refresh(user)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Email already in the system")
    except Exception:
        db.rollback()
        raise
    
    return user


def add_query_db(query: UserQuery, answer: str, db: Session):
    try:
        new_query = Queries(query=query.query, answer=answer, user_id=query.user_id)
        db.add(new_query)
        db.commit()
        db.refresh(new_query)
    except Exception:
        db.rollback()
        raise

    return new_query

def validate_user_exists(user_id: int, db: Session):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user