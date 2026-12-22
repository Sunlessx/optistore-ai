from pathlib import Path

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from optistore.api.deps import LocationDep, SessionDep, SettingsDep
from optistore.api.schemas import DuplicatesOut, LocationCreate, LocationOut
from optistore.db.models import Location
from optistore.db.reports import duplicate_files

router = APIRouter(prefix="/locations", tags=["locations"])


@router.post("", status_code=status.HTTP_201_CREATED)
def create_location(
    body: LocationCreate, session: SessionDep, settings: SettingsDep
) -> LocationOut:
    folder = Path(body.uri).resolve()
    allowed = [root.resolve() for root in settings.allowed_roots]
    if not any(folder.is_relative_to(root) for root in allowed):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "this folder is not inside OPTISTORE_ALLOWED_ROOTS"
        )
    if not folder.is_dir():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "this folder does not exist")

    location = Location(name=body.name, kind=body.kind, uri=str(folder))
    session.add(location)
    try:
        session.commit()
    except IntegrityError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, "this folder was already added") from error
    return LocationOut.model_validate(location)


@router.get("")
def list_locations(session: SessionDep) -> list[LocationOut]:
    locations = session.scalars(select(Location).order_by(Location.id))
    return [LocationOut.model_validate(location) for location in locations]


@router.get("/{location_id}/duplicates")
def list_duplicates(location: LocationDep, session: SessionDep) -> DuplicatesOut:
    groups = duplicate_files(session, location.id)
    return DuplicatesOut.model_validate(
        {"groups": groups, "reclaimable_bytes": sum(group.reclaimable_bytes for group in groups)},
        from_attributes=True,
    )
