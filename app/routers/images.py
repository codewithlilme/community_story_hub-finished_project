from fastapi import APIRouter, Depends, File, UploadFile

from app.core.dependencies import get_current_user, get_image_service
from app.schemas.story import StoryResponse
from app.services.image_service import ImageService

router = APIRouter(tags=["Images"])


@router.put("/images/{story_id}", response_model=StoryResponse, summary="Upload or replace a story image")
@router.put("/stories/{story_id}/image", response_model=StoryResponse, include_in_schema=False)
async def upload_or_replace_image(
    story_id: str,
    file: UploadFile = File(..., description="JPEG, PNG or WebP"),
    user: dict = Depends(get_current_user),
    service: ImageService = Depends(get_image_service),
):
    """Attach an image to your story, or replace the existing one."""
    return await service.set_image(story_id, user, file)


@router.delete("/images/{story_id}", response_model=StoryResponse, summary="Remove a story image")
@router.delete("/stories/{story_id}/image", response_model=StoryResponse, include_in_schema=False)
async def remove_image(
    story_id: str,
    user: dict = Depends(get_current_user),
    service: ImageService = Depends(get_image_service),
):
    return await service.remove_image(story_id, user)
