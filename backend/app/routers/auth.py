import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr
from sqlalchemy.orm import Session

from app.auth.utils import hash_password, verify_password, create_access_token
from app.auth.dependencies import get_current_user
from app.db import get_db
from app.models import User, Organization
from app.models.user import UserRole

router = APIRouter(prefix="/auth", tags=["auth"])


class RegisterRequest(BaseModel):
    org_name: str
    email: EmailStr
    password: str


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserResponse(BaseModel):
    id: uuid.UUID
    email: str
    role: str
    org_id: uuid.UUID

    model_config = {"from_attributes": True}


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(body: RegisterRequest, db: Session = Depends(get_db)):
    if db.query(User).filter(User.email == body.email).first():
        raise HTTPException(status_code=400, detail="Email already registered")

    org = Organization(name=body.org_name)
    db.add(org)
    db.flush()

    user = User(
        email=body.email,
        hashed_password=hash_password(body.password),
        role=UserRole.agronomist,
        org_id=org.id,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_access_token({"sub": str(user.id), "role": user.role})
    return TokenResponse(access_token=token)


@router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == body.email).first()
    if not user or not verify_password(body.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    token = create_access_token({"sub": str(user.id), "role": user.role})
    return TokenResponse(access_token=token)


@router.get("/me", response_model=UserResponse)
def me(current_user: User = Depends(get_current_user)):
    return current_user


class InviteMemberRequest(BaseModel):
    email: EmailStr
    password: str
    role: str = "farmer"  # "farmer" or "agronomist"


@router.post("/members", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def invite_member(
    body: InviteMemberRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Add a new member to the current user's organization. Requires agronomist role."""
    if current_user.role != UserRole.agronomist:
        raise HTTPException(status_code=403, detail="Only agronomists can invite members")

    if body.role not in ("farmer", "agronomist"):
        raise HTTPException(status_code=400, detail="Role must be 'farmer' or 'agronomist'")

    if db.query(User).filter(User.email == body.email).first():
        raise HTTPException(status_code=400, detail="Email already registered")

    member = User(
        email=body.email,
        hashed_password=hash_password(body.password),
        role=UserRole(body.role),
        org_id=current_user.org_id,
    )
    db.add(member)
    db.commit()
    db.refresh(member)
    return member
