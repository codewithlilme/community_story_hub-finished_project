from fastapi import APIRouter, Depends, Query, Response, status

from app.core.dependencies import get_current_user, get_story_service
from app.schemas.story import StoryCreate, StoryListResponse, StoryResponse, StoryUpdate
from app.services.story_service import StoryService

router = APIRouter(prefix="/stories", tags=["Stories"])


@router.post("", response_model=StoryResponse, status_code=status.HTTP_201_CREATED)
async def create_story(
    payload: StoryCreate,
    user: dict = Depends(get_current_user),
    service: StoryService = Depends(get_story_service),
):
    return await service.create_story(user, payload)


@router.get("", response_model=StoryListResponse)
async def list_stories(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    tribe: str | None = Query(None, description="Filter by approved tribe/community name"),
    author_id: str | None = Query(None, description="Filter by author ID"),
    service: StoryService = Depends(get_story_service),
):
    return await service.list_stories(page=page, page_size=page_size, tribe=tribe, author_id=author_id)


@router.get("/{story_id}", response_model=StoryResponse)
async def get_story(story_id: str, service: StoryService = Depends(get_story_service)):
    return await service.get_story(story_id)


@router.patch("/{story_id}", response_model=StoryResponse, summary="Update an owned story")
async def update_story(
    story_id: str,
    payload: StoryUpdate,
    user: dict = Depends(get_current_user),
    service: StoryService = Depends(get_story_service),
):
    return await service.update_story(story_id, user, payload)


@router.delete("/{story_id}", status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
async def delete_story(
    story_id: str,
    user: dict = Depends(get_current_user),
    service: StoryService = Depends(get_story_service),
):
    await service.delete_story(story_id, user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
