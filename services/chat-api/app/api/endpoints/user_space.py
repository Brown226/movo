from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from app.api.principal import ApiPrincipal, require_end_user_principal
from app.services.personal_knowledge.service import PersonalKnowledgeService
from app.services import user_space_service


router = APIRouter(dependencies=[Depends(require_end_user_principal)])
service = PersonalKnowledgeService()


def _response(data: Any) -> dict[str, Any]:
    return {"code": 0, "message": "success", "data": data}


class DeleteUploadsPayload(BaseModel):
    objectPaths: list[str] = Field(default_factory=list, max_length=1000)


class DeleteExecutionPayload(BaseModel):
    paths: list[str] = Field(default_factory=list, max_length=1000)


class ClearExecutionPayload(BaseModel):
    scope: Literal["all", "workspace", "conversation"] = "workspace"
    conversationId: str = ""


@router.get("/user-space/overview")
async def get_overview(principal: ApiPrincipal = Depends(require_end_user_principal)):
    return _response(await user_space_service.build_overview(principal.main_id, principal.user_id))


@router.get("/user-space/uploads")
async def list_uploads(principal: ApiPrincipal = Depends(require_end_user_principal)):
    return _response(await user_space_service.list_chat_uploads(principal.main_id, principal.user_id))


@router.post("/user-space/uploads/delete")
async def delete_uploads(payload: DeleteUploadsPayload, principal: ApiPrincipal = Depends(require_end_user_principal)):
    result = await user_space_service.delete_chat_uploads(principal.main_id, principal.user_id, payload.objectPaths)
    return _response(result)


@router.get("/user-space/knowledge")
async def list_knowledge(
    keyword: str = "",
    page: int = Query(default=1, ge=1),
    pageSize: int = Query(default=50, ge=1, le=100),
    principal: ApiPrincipal = Depends(require_end_user_principal),
):
    result = await service.list_resources(
        main_id=principal.main_id, user_id=principal.user_id, view="mine",
        directory_id="all", keyword=keyword, page=page, page_size=pageSize,
        exclude_conversation_artifacts=True,
    )
    return _response(result)


@router.get("/user-space/execution")
async def list_execution(principal: ApiPrincipal = Depends(require_end_user_principal)):
    return _response(await user_space_service.list_execution_files(principal.main_id, principal.user_id))


@router.post("/user-space/execution/delete")
async def delete_execution(payload: DeleteExecutionPayload, principal: ApiPrincipal = Depends(require_end_user_principal)):
    result = user_space_service.delete_execution_paths(principal.main_id, principal.user_id, payload.paths)
    return _response(result)


@router.post("/user-space/execution/clear")
async def clear_execution(payload: ClearExecutionPayload, principal: ApiPrincipal = Depends(require_end_user_principal)):
    try:
        result = user_space_service.clear_execution_space(
            principal.main_id, principal.user_id, payload.scope, payload.conversationId,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _response(result)
