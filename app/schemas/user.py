from datetime import datetime
from typing import Dict, List, Optional
import uuid

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class UserProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    first_name: str
    last_name: str
    email: EmailStr
    global_role: str
    department_or_org: Optional[str]
    bio: Optional[str]
    skills: List[str]
    portfolio_links: Dict[str, str]
    is_seeking_project: bool
    is_active: bool
    created_at: datetime
    updated_at: datetime


class UserProfileUpdate(BaseModel):
    first_name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    last_name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    department_or_org: Optional[str] = Field(default=None, max_length=200)
    bio: Optional[str] = Field(default=None, max_length=1000)
    skills: Optional[List[str]] = None
    portfolio_links: Optional[Dict[str, str]] = None
    is_seeking_project: Optional[bool] = None