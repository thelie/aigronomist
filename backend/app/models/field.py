import uuid
from datetime import datetime, date

from sqlalchemy import String, DateTime, ForeignKey, Float, Date, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class Field(Base):
    __tablename__ = "fields"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    farm_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("farms.id"), nullable=False)
    # PostGIS geometry stored as WKT text for portability; actual PostGIS type set via DDL
    geometry_wkt: Mapped[str | None] = mapped_column(String, nullable=True)
    area_ha: Mapped[float | None] = mapped_column(Float, nullable=True)
    crop_type: Mapped[str | None] = mapped_column(String(100), nullable=True)
    planting_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    farm: Mapped["Farm"] = relationship("Farm", back_populates="fields")
    satellite_observations: Mapped[list["SatelliteObservation"]] = relationship(
        "SatelliteObservation", back_populates="field", cascade="all, delete-orphan"
    )
    weather_snapshots: Mapped[list["WeatherSnapshot"]] = relationship(
        "WeatherSnapshot", back_populates="field", cascade="all, delete-orphan"
    )
    yield_predictions: Mapped[list["YieldPrediction"]] = relationship(
        "YieldPrediction", back_populates="field", cascade="all, delete-orphan"
    )
    prescriptions: Mapped[list["Prescription"]] = relationship(
        "Prescription", back_populates="field", cascade="all, delete-orphan"
    )
    soil_profile: Mapped["SoilProfile | None"] = relationship(
        "SoilProfile", back_populates="field", cascade="all, delete-orphan", uselist=False
    )
