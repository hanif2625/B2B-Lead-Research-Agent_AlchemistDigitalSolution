import asyncio

from fastapi import APIRouter, Depends, HTTPException

from app.deps import require_api_key
from app.models import ICPCriteria
from app.services import repository as repo

router = APIRouter(prefix="/api/v1/icps", tags=["icps"], dependencies=[Depends(require_api_key)])


@router.post("", status_code=201)
async def create_icp(icp: ICPCriteria):
    return await asyncio.to_thread(repo.create_icp, icp)


@router.get("")
async def list_icps():
    return await asyncio.to_thread(repo.list_icps)


@router.get("/{icp_id}")
async def get_icp(icp_id: str):
    row = await asyncio.to_thread(repo.get_icp, icp_id)
    if not row:
        raise HTTPException(404, "ICP not found")
    return row
