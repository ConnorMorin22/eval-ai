from pydantic import BaseModel, EmailStr, ConfigDict

class Query(BaseModel):
    query: str

class UserQuery(Query):
    user_id: int
    query: str

class UserCreate(BaseModel):
    name: str
    email: EmailStr

class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: EmailStr

class QueryCreate(BaseModel):
    query: str
    answer: str
    user_id: int