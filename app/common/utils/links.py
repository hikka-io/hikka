from pydantic import HttpUrl, TypeAdapter, ValidationError
from app import constants
import re


CONTACT_SCHEMES = ["mailto:", "tel:"]
WEB_SCHEMES = ["https://", "http://"]

http_url = TypeAdapter(HttpUrl)


def is_too_long(url: str) -> bool:
    return len(url) > constants.MAX_LINK_LENGTH


# Browsers skip control characters, so they can hide the real address
def has_control_characters(url: str) -> bool:
    return re.search(r"[\x00-\x1f\x7f]", url) is not None


def has_web_scheme(url: str) -> bool:
    return url.lower().startswith(tuple(WEB_SCHEMES))


def is_http_url(url: str) -> bool:
    try:
        http_url.validate_python(url)
    except ValidationError:
        return False

    return True


def is_valid_link(url: str) -> bool:
    """Check if link leads to the other website"""

    if is_too_long(url):
        return False

    if has_control_characters(url):
        return False

    if not has_web_scheme(url):
        return False

    return is_http_url(url)


def is_text_link(url: str) -> bool:
    """Check if link can be used in the text, same rules as in the editor"""

    if is_too_long(url):
        return False

    if has_control_characters(url):
        return False

    # Other website
    if has_web_scheme(url):
        return is_http_url(url)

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
