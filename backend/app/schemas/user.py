from pydantic import BaseModel, EmailStr, Field, ConfigDict
import uuid
from datetime import datetime

# shared fields across schemas 
class UserBase(BaseModel):
    email:EmailStr
    username: str = Field(
        min_length=3,
        max_length=100
    )
# Schema used for user registration input
class UserCreate(UserBase):
    password: str = Field(
        min_length=8,
        max_length=128
    )
# Schema used for API responses
class UserResponse(UserBase):
    id: uuid.UUID
    is_active: bool
    is_verified: bool
    created_at: datetime
    updated_at: datetime
    profile_picture: str | None = None
    role: str
    model_config = ConfigDict(from_attributes=True) # Allows Pydantic to read SQLAlchemy models

class UserRegisterSuccessResponse(BaseModel):
    status: str = "success"
    message: str = "User registered successfully"
    data: UserResponse # This embeds existing user response fields

# for login and register
class UserLogin(BaseModel):
    email:EmailStr
    password: str

class TokenResponse(BaseModel):
    status: str = "success"
    message: str = "Login successful" 
    access_token: str
    token_type: str = "bearer"