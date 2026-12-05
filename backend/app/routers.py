from fastapi import APIRouter, Depends
from .database import DBsession
from .services import AIService, get_ai_service, add_user_db, add_query_db, validate_user_exists
from .schema import Query, UserCreate, UserRead, UserQuery

verification_router = APIRouter(
    prefix="",
    tags=["root"],
    responses={404: {"description": "Not Found"}}
)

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
def get_ai_response(body: UserQuery, db: DBsession, service: AIService = Depends(get_ai_service)):
    validate_user_exists(user_id=body.user_id, db=db)
    answer_message = service.answer(body.query)
    add_query_db(query=body, answer=answer_message["answer"], db=db)
    return answer_message

@user_router.post("", response_model=UserRead)
def add_user(user_data: UserCreate, db: DBsession):
   user = add_user_db(user_data, db)
   return user

@verification_router.get("/")
async def api_validation():
    return {"message": "API is running..."}
