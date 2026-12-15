from fastapi import APIRouter, Depends, Query

from app.core.dependencies import get_story_service, get_tribe_service
from app.core.exceptions import NotFoundError
from app.schemas.story import StoryListResponse
from app.schemas.tribe import TribeResponse
from app.services.tribe_service import TribeService
from app.services.story_service import StoryService
from app.utils.object_id import parse_object_id

router = APIRouter(prefix="/tribes", tags=["Tribes"])


@router.get("", response_model=list[TribeResponse])
async def list_tribes(service: TribeService = Depends(get_tribe_service)):
    """The approved list of tribes/communities that stories may be tagged with."""
    return [TribeResponse.from_document(t) for t in await service.list_all()]


@router.get("/{tribe_id}", response_model=TribeResponse, summary="Get an approved community")
async def get_tribe(tribe_id: str, service: TribeService = Depends(get_tribe_service)):
    tribe = await service.get_by_id(parse_object_id(tribe_id, message="Tribe/community not found."))
    if tribe is None:
        raise NotFoundError("Tribe/community not found.")
    return TribeResponse.from_document(tribe)


@router.get("/{tribe_id}/stories", response_model=StoryListResponse, summary="List published stories by community")
async def list_tribe_stories(
    tribe_id: str,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    tribes: TribeService = Depends(get_tribe_service),
    stories: StoryService = Depends(get_story_service),
):
    tribe = await tribes.get_by_id(parse_object_id(tribe_id, message="Tribe/community not found."))
    if tribe is None:
        raise NotFoundError("Tribe/community not found.")
    return await stories.list_stories(page=page, page_size=page_size, tribe=tribe["name"])
