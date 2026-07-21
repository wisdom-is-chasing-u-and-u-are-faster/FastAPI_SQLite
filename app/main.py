from fastapi import FastAPI
from app.routers import user, item, healthcare
from app.database import Base, engine

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Simple HIPAA-Compliant Healthcare Web Application Platform Core REST API")

app.include_router(user.router, prefix="/api/users", tags=["Users"])
app.include_router(item.router, prefix="/api", tags=["items"])
app.include_router(
    healthcare.router,
    prefix="/api/healthcare",
    tags=["Healthcare"])
