# request model for posting a review

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

ClassMethod = Literal["in-person", "hybrid", "online", "online with in-person exams"]
OrderMethod = Literal["dine-in", "drive-through", "pickup", "delivery", "other app delivery"]
Tag = Annotated[str, Field(min_length=1, max_length=30)]
Diet = Literal[
    "halal",
    "vegan",
    "vegetarian",
    "hindu",
    "pescetarian",
    "kosher",
    "lactose-intolerant",
    "gluten-free",
]


class NewReview(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["educational", "dining", "resource"]
    rating: float = Field(ge=1, le=5)
    title: str = Field(min_length=1, max_length=40)
    comment: str = Field(min_length=1, max_length=500)
    tags: list[Tag] = Field(default_factory=list, max_length=8)
    anonymous: bool = False

    # educational: offering or instructor
    offering_id: int | None = None
    instructor_id: int | None = None
    class_method: ClassMethod | None = None
    student_tips: str | None = Field(default=None, max_length=100)

    # dining
    dining_id: int | None = None
    ordered_items: list[str] = Field(default_factory=list, max_length=20)
    diner_count: int = Field(default=1, ge=1, le=50)
    spent_min: int = Field(default=0, ge=0, le=1000)
    spent_max: int = Field(default=10, ge=1, le=1000)
    order_method: OrderMethod = "dine-in"
    cleanliness_rating: float | None = Field(default=None, ge=1, le=5)
    service_rating: float | None = Field(default=None, ge=1, le=5)
    spiciness_rating: float | None = Field(default=None, ge=1, le=5)
    recommended_food: list[str] = Field(default_factory=list, max_length=20)
    avoid_food: list[str] = Field(default_factory=list, max_length=20)
    accommodates_diets: list[Diet] = Field(default_factory=list)
    drive_through: bool | None = None
    quick_service: bool | None = None
    recommend_couples: bool | None = None
    recommend_groups: bool | None = None

    # resource
    resource_type: str | None = None
    campus_staff: list[str] = Field(default_factory=list, max_length=10)

    @field_validator("rating", "cleanliness_rating", "service_rating", "spiciness_rating")
    @classmethod
    def two_decimals(cls, value: float | None) -> float | None:
        return None if value is None else round(value, 2)
