from pydantic import Field, field_validator
from app.schemas import CustomModel
from collections import defaultdict
from typing import Literal
from app import constants
from enum import Enum

from app.common.schemas.feed import (
    CollectionContentTypes,
    CommentContentTypes,
    ArticleContentTypes,
    ReviewContentTypes,
    ArticleCategories,
    FeedContentTypes,
)


TitleLanguage = Literal["title_ua", "title_en", "title_ja"]
NameLanguage = Literal["name_ua", "name_en", "name_native"]
UIEffect = Literal["snowfall", "sakura"]
BackdropStyle = Literal["none", "glow"]
FavouritesTab = Literal[
    constants.CONTENT_COLLECTION,
    constants.CONTENT_CHARACTER,
    constants.CONTENT_PERSON,
    constants.CONTENT_ANIME,
    constants.CONTENT_MANGA,
    constants.CONTENT_NOVEL,
]


class UIWidgetEnum(str, Enum):
    collections = "collections"
    top_anime = "top_anime"
    articles = "articles"
    ongoings = "ongoings"
    schedule = "schedule"
    profile = "profile"
    tracker = "tracker"
    history = "history"
    feed = "feed"
    list = "list"


class OKLCHColor(CustomModel):
    l: float = Field(ge=0, le=1)  # noqa: E741
    c: float = Field(ge=0, le=0.4)
    h: float = Field(ge=0, le=360)


class UISurfaceOverrides(CustomModel):
    background: OKLCHColor | None = None
    foreground: OKLCHColor | None = None
    card: OKLCHColor | None = None
    card_foreground: OKLCHColor | None = None
    popover: OKLCHColor | None = None
    popover_foreground: OKLCHColor | None = None
    secondary: OKLCHColor | None = None
    secondary_foreground: OKLCHColor | None = None
    muted: OKLCHColor | None = None
    muted_foreground: OKLCHColor | None = None
    accent: OKLCHColor | None = None
    accent_foreground: OKLCHColor | None = None
    border: OKLCHColor | None = None
    input: OKLCHColor | None = None
    ring: OKLCHColor | None = None


class UIBackdrop(CustomModel):
    intensity: float = Field(0.3, ge=0, le=1)
    height: float = Field(1, ge=0, le=1)
    style: BackdropStyle | None = None
    color: OKLCHColor | None = None


class UIOverrides(CustomModel):
    light: UISurfaceOverrides | None = None
    dark: UISurfaceOverrides | None = None


class UIStyles(CustomModel):
    overrides: UIOverrides | None = None
    backdrop: UIBackdrop | None = None
    brand: OKLCHColor | None = None

    radius: str | None = Field(
        default=None,
        pattern=r"(?i)^-?\d+(\.\d+)?(px|rem|em|%|vh|vw|ch|ex|vmin|vmax)$",
    )


class UIFeedWidget(CustomModel):
    side: Literal["left", "center", "right"]
    slug: UIWidgetEnum
    order: int


class UIFeedSettings(CustomModel):
    collection_content_types: list[CollectionContentTypes] | None = Field(
        default=None, max_length=10
    )
    comment_content_types: list[CommentContentTypes] | None = Field(
        default=None, max_length=10
    )
    article_content_types: list[ArticleContentTypes] | None = Field(
        default=None, max_length=10
    )
    review_content_types: list[ReviewContentTypes] | None = Field(
        default=None, max_length=10
    )
    article_categories: list[ArticleCategories] | None = Field(
        default=None, max_length=10
    )
    feed_content_types: list[FeedContentTypes] | None = Field(
        default=None, max_length=10
    )
    only_followed: bool = False

    widgets: list[UIFeedWidget] = [
        UIFeedWidget(side="left", slug="profile", order=1),
        UIFeedWidget(side="left", slug="tracker", order=2),
        UIFeedWidget(side="left", slug="history", order=3),
        UIFeedWidget(side="center", slug="ongoings", order=1),
        UIFeedWidget(side="center", slug="feed", order=2),
        UIFeedWidget(side="right", slug="schedule", order=1),
        UIFeedWidget(side="right", slug="list", order=2),
    ]

    @field_validator("widgets")
    @classmethod
    def validate_widgets(cls, widgets):
        # Slugs must be unique
        slugs = [w.slug for w in widgets]
        if len(slugs) != len(set(slugs)):
            raise ValueError("Widget slugs must be unique")

        # Orders must be unique per side and sequential starting from 1
        sides = defaultdict(list)
        for w in widgets:
            sides[w.side].append(w.order)

        for side, orders in sides.items():
            orders.sort()
            expected = list(range(1, len(orders) + 1))
            if orders != expected:
                raise ValueError(
                    f"Orders for side '{side}' must be sequential starting from 1"
                )

        return widgets


class UIPreferences(CustomModel):
    # TODO: remove me later
    effects: list[UIEffect] | None = Field(default=None, max_length=10)

    feed: UIFeedSettings = Field(default_factory=lambda: UIFeedSettings())
    secondary_title_language: TitleLanguage | None = None
    score: Literal["mal", "native"] | None = None
    title_language: TitleLanguage | None = None
    name_language: NameLanguage | None = None
    favourites_tab: FavouritesTab | None = None
    effect: UIEffect | None = None
    show_nsfw: bool = False
    overlay: bool = True

    home_widgets: list[UIWidgetEnum] = [
        "tracker",
        "history",
        "ongoings",
        "schedule",
    ]

    @field_validator("home_widgets")
    def validate_home_widgets(cls, widgets):
        if len(widgets) != len(set(widgets)):
            raise ValueError("Repeated widget not allowed")

        return widgets


class UserAppearance(CustomModel):
    styles: UIStyles | None = None
    preferences: UIPreferences | None = None


# Args
class UserCustomizationArgs(CustomModel):
    preferences: UIPreferences
    styles: UIStyles


# Responses
class UserCustomizationResponse(CustomModel):
    preferences: UIPreferences
    styles: UIStyles
