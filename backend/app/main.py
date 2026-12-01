from fastapi import FastAPI
from . import routers, models
from .database import Base, engine
from contextlib import asynccontextmanager


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield

app = FastAPI(lifespan=lifespan)

app.include_router(routers.router)
app.include_router(routers.user_router)

@app.get('/')
async def api_validation():
    return {"message": "API is running..."}

