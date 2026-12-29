from collections import OrderedDict

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.user import Classroom, Major
from app.schemas.dict import (
    ClassBrief,
    ClassDetailItem,
    DisciplineTreeNode,
    MajorCategoryTreeNode,
    MajorsTreeResponse,
    MajorWithClasses,
)


class DictService:
    @staticmethod
    def get_majors_tree(db: Session) -> MajorsTreeResponse:
        majors = list(
            db.scalars(
                select(Major)
                .where(Major.is_active == True)  # noqa: E712
                .order_by(Major.sort_order.asc(), Major.id.asc())
            ).all()
        )
        classes = list(
            db.scalars(
                select(Classroom)
                .where(Classroom.is_active == True)  # noqa: E712
                .order_by(Classroom.major_id.asc(), Classroom.grade_year.asc(), Classroom.id.asc())
            ).all()
        )

        classes_by_major: dict[int, list[ClassBrief]] = {}
        for cls in classes:
            classes_by_major.setdefault(cls.major_id, []).append(
                ClassBrief(
                    id=cls.id,
                    major_id=cls.major_id,
                    name=cls.name,
                    grade_year=cls.grade_year,
                )
            )

        major_map: dict[int, Major] = {m.id: m for m in majors}
        flat_majors: list[MajorWithClasses] = []
        disc_map: OrderedDict[str, OrderedDict[str, list[MajorWithClasses]]] = OrderedDict()

        for m in majors:
            item = MajorWithClasses(
                id=m.id,
                discipline=m.discipline,
                major_category=m.major_category,
                name=m.name,
                code=m.code,
                classes=classes_by_major.get(m.id, []),
            )
            flat_majors.append(item)
            cat_map = disc_map.setdefault(m.discipline, OrderedDict())
            cat_map.setdefault(m.major_category, []).append(item)

        tree: list[DisciplineTreeNode] = []
        for discipline, cat_map in disc_map.items():
            cat_nodes = [
                MajorCategoryTreeNode(value=cat, label=cat, children=m_list)
                for cat, m_list in cat_map.items()
            ]
            tree.append(
                DisciplineTreeNode(value=discipline, label=discipline, children=cat_nodes)
            )

        flat_classes: list[ClassDetailItem] = []
        for cls in classes:
            m = major_map.get(cls.major_id)
            if m is None:
                continue
            flat_classes.append(
                ClassDetailItem(
                    id=cls.id,
                    major_id=cls.major_id,
                    major_name=m.name,
                    discipline=m.discipline,
                    major_category=m.major_category,
                    name=cls.name,
                    grade_year=cls.grade_year,
                )
            )

        return MajorsTreeResponse(tree=tree, majors=flat_majors, classes=flat_classes)

    @staticmethod
    def list_classes(db: Session, major_id: int | None = None) -> list[ClassDetailItem]:
        stmt = (
            select(Classroom, Major)
            .join(Major, Major.id == Classroom.major_id)
            .where(Classroom.is_active == True, Major.is_active == True)  # noqa: E712
        )
        if major_id is not None:
            stmt = stmt.where(Classroom.major_id == major_id)
        rows = db.execute(
            stmt.order_by(Major.sort_order.asc(), Classroom.grade_year.asc(), Classroom.id.asc())
        ).all()
        return [
            ClassDetailItem(
                id=cls.id,
                major_id=cls.major_id,
                major_name=m.name,
                discipline=m.discipline,
                major_category=m.major_category,
                name=cls.name,
                grade_year=cls.grade_year,
            )
            for cls, m in rows
        ]
