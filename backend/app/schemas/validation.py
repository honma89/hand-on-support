"""Input checks shared by several schemas."""
from typing import Annotated, Any

from pydantic import AfterValidator

# The largest number a Postgres INTEGER column can hold.
MAX_INT = 2_147_483_647


def _not_null(value: Any) -> Any:
    if value is None:
        raise ValueError("This field can't be empty.")
    return value


# For update schemas, where None is the default and means "not sent":
# leaving the field out is fine, but clearing a required one isn't.
NotNull = AfterValidator(_not_null)


def _image_url(value: str | None) -> str | None:
    """A web address, or a path on this site such as an uploaded file's."""
    if not value:
        return None
    is_local_path = value.startswith("/") and not value.startswith(("//", "/\\"))
    if not is_local_path and not value.lower().startswith(("http://", "https://")):
        raise ValueError("The image must be a web address starting with http:// or https://.")
    return value


ImageUrl = Annotated[str | None, AfterValidator(_image_url)]
