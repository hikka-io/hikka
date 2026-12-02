from pydantic import HttpUrl, TypeAdapter, ValidationError
from app import constants
import re


CONTACT_SCHEMES = ["mailto:", "tel:"]
WEB_SCHEMES = ["https://", "http://"]

http_url = TypeAdapter(HttpUrl)


def is_valid_link(url: str) -> bool:
    """Check parts which are the same for all kinds of links"""

    if len(url) > constants.MAX_LINK_LENGTH:
        return False

    # Browsers skip control characters, so they can hide the real address
    if re.search(r"[\x00-\x1f\x7f]", url):
        return False

    if not url.lower().startswith(tuple(WEB_SCHEMES)):
        return False

    try:
       http_url.validate_python(url)
    except ValidationError:
        return False

    return True


def is_text_link(url: str) -> bool:
    """Check if link can be used in the text, same rules as in the editor"""

    if not is_valid_link(url):
        return False

    # Email or phone number
    for scheme in CONTACT_SCHEMES:
        if url.lower().startswith(scheme):
            return len(url) > len(scheme)

    # Anchor on the same page
    if url.startswith("#"):
        return True

    # Browsers treat both of these as links to the other website
    if url.startswith(("//", "/\\")):
        return False

    # Other page of the same website
    return url.startswith("/")
