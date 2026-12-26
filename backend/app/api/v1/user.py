from fastapi import APIRouter, Depends
from app.dependencies.auth import get_current_admin, get_current_user
from app.models.user import User
from app.schemas.user import UserResponse
from sqlalchemy.orm import Session
from app.core.database import get_db

router = APIRouter()

@router.get("/me", response_model=UserResponse)
async def get_me(current_user: User = Depends(get_current_user)):
    return current_user


@router.get("/admin/users")
def list_users(admin: User = Depends(get_current_admin), db: Session = Depends(get_db)):
    ...