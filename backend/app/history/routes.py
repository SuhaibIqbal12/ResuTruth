from uuid import UUID
from fastapi import APIRouter, Depends, Query, Response
from ..auth import User, get_current_user
from ..usage import UsageStore, get_usage_store
from ..errors import ApplicationError
from .models import HistoryRecord

router = APIRouter(prefix="/api/history", tags=["analysis history"])


async def history_user(user: User | None = Depends(get_current_user)) -> User:
    if user is None:
        raise ApplicationError(
            "AUTHENTICATION_REQUIRED",
            "Sign in to access saved analysis history. History is unavailable in unmetered local mode.",
            401,
        )
    return user


@router.get("")
async def recent(
    response: Response,
    limit: int = Query(20, ge=1, le=50),
    before: UUID | None = None,
    user: User = Depends(history_user),
    store: UsageStore = Depends(get_usage_store),
):
    response.headers["Cache-Control"] = "no-store"
    rows = await store.rpc(
        "resutruth_history_list",
        {
            "p_user": str(user.id),
            "p_limit": limit,
            "p_before": str(before) if before else None,
        },
    )
    records = [HistoryRecord.model_validate(r) for r in rows]
    return {
        "analyses": records,
        "next_cursor": str(records[-1].analysis_id) if len(records) == limit else None,
    }


@router.get("/{analysis_id}", response_model=HistoryRecord)
async def detail(
    analysis_id: UUID,
    response: Response,
    user: User = Depends(history_user),
    store: UsageStore = Depends(get_usage_store),
):
    response.headers["Cache-Control"] = "no-store"
    row = await store.rpc(
        "resutruth_history_get", {"p_user": str(user.id), "p_key": str(analysis_id)}
    )
    if not row:
        raise ApplicationError(
            "ANALYSIS_NOT_FOUND",
            "This saved analysis is unavailable or has been deleted.",
            404,
        )
    return HistoryRecord.model_validate(row)


@router.delete("/{analysis_id}", status_code=204)
async def delete(
    analysis_id: UUID,
    user: User = Depends(history_user),
    store: UsageStore = Depends(get_usage_store),
):
    # Always 204: another user's identifier must not reveal existence.
    await store.rpc(
        "resutruth_history_delete", {"p_user": str(user.id), "p_key": str(analysis_id)}
    )
    return Response(status_code=204, headers={"Cache-Control": "no-store"})
