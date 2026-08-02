from pydantic import BaseModel
from typing import Optional


class Issue(BaseModel):
    title: str
    severity: str
    description: str
    details: Optional[str] = None   # raw traceback, shown collapsed in the report