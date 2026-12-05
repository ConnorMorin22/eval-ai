from fastapi import FastAPI
from . import routers

app = FastAPI()

app.include_router(routers.router)
app.include_router(routers.user_router)
app.include_router(routers.verification_router)

