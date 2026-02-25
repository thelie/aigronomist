import uuid
from datetime import datetime

from sqlalchemy import String, DateTime, ForeignKey, Integer, func, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class Prescription(Base):
    __tablename__ = "prescriptions"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    field_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("fields.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    content_md: Mapped[str] = mapped_column(Text, nullable=False)
    model_used: Mapped[str] = mapped_column(String(100), nullable=False, default="claude-sonnet-4-6")
    prompt_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    completion_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)

    field: Mapped["Field"] = relationship("Field", back_populates="prescriptions")
