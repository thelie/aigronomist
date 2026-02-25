from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.routers import auth, farms, fields, satellite, weather, soil, prediction, prescription

app = FastAPI(
    title="Aigronomist API",
    description="Crop yield prediction and prescription web application",
    version="0.1.0",
    debug=settings.debug,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.include_router(auth.router)
app.include_router(farms.router)
app.include_router(fields.router)
app.include_router(satellite.router)
app.include_router(weather.router)
app.include_router(soil.router)
app.include_router(prediction.router)
app.include_router(prescription.router)


@app.get("/health")
def health_check():
    return {"status": "ok", "version": "0.1.0"}
