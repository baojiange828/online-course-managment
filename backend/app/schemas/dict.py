from pydantic import BaseModel, ConfigDict, Field


class ClassBrief(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    major_id: int
    name: str
    grade_year: int


class MajorWithClasses(BaseModel):
    id: int
    discipline: str
    major_category: str
    name: str
    code: str
    classes: list[ClassBrief] = Field(default_factory=list)


class MajorCategoryTreeNode(BaseModel):
    value: str
    label: str
    children: list[MajorWithClasses] = Field(default_factory=list)


class DisciplineTreeNode(BaseModel):
    value: str
    label: str
    children: list[MajorCategoryTreeNode] = Field(default_factory=list)


class ClassDetailItem(BaseModel):
    id: int
    major_id: int
    major_name: str
    discipline: str
    major_category: str
    name: str
    grade_year: int


class MajorsTreeResponse(BaseModel):
    tree: list[DisciplineTreeNode] = Field(default_factory=list)
    majors: list[MajorWithClasses] = Field(default_factory=list)
    classes: list[ClassDetailItem] = Field(default_factory=list)
