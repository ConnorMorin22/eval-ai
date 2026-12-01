from fastapi import APIRouter, Depends
from .database import DBsession
from .services import AIService, get_ai_service, add_user_db
from .schema import Query, UserCreate, UserRead

router = APIRouter(
    prefix="/api",
    tags=["api"],
    responses={404: {"description": "Not Found"}}
)

user_router = APIRouter(
    prefix="/user",
    tags=["user"],
    responses={404: {"description": "Not Found"}}
)

@router.post("", tags=["api"])
def get_ai_response(body: Query, service: AIService = Depends(get_ai_service)):
    return service.answer(body)

@user_router.post("", response_model=UserRead)
def add_user(user_data: UserCreate, db: DBsession):
   user = add_user_db(user_data, db)
   return user