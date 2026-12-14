from fastapi import FastAPI
from app.core.config import settings
from app.database.connection import Base, engine
from app.api import routes_sessions, routes_emf, routes_temperature, routes_pir, routes_events

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Paranormal and Environmental Analysis Toolkit for Monitoring and Observation (V1.0 Software-First Prototype)",
)

app.include_router(routes_sessions.router)
app.include_router(routes_emf.router)
app.include_router(routes_temperature.router)
app.include_router(routes_pir.router)
app.include_router(routes_events.router)


@app.get("/health")
def health_check():
    return {
        "status": "online",
        "app": settings.app_name,
        "version": settings.app_version,
        "disclaimer": "PHANTOM records and analyses environmental observations; it does not establish paranormal causes.",
    }
