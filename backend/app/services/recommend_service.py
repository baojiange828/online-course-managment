from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.user import Classroom, Course, CourseEnrollment, Major, Student, User
from app.schemas.recommend import RecommendCoursesResponse, RecommendedCourseItem
from app.services.course_service import _get_course_teachers_map


class RecommendService:
    @staticmethod
    def recommend_courses(db: Session, student: User) -> RecommendCoursesResponse:
        # Student's existing enrollments
        student_enrollments = list(
            db.scalars(
                select(CourseEnrollment).where(CourseEnrollment.student_id == student.id)
            ).all()
        )
        enrolled_ids = {e.course_id for e in student_enrollments if e.status == "enrolled"}
        status_map = {e.course_id: e.status for e in student_enrollments if e.status != "enrolled"}

        # Enrolled course metadata for prereq & tag matching
        enrolled_courses: list[Course] = []
        if enrolled_ids:
            enrolled_courses = list(
                db.scalars(select(Course).where(Course.id.in_(list(enrolled_ids)))).all()
            )
        enrolled_title_map = {c.id: c.title for c in enrolled_courses}
        enrolled_tags_lower: set[str] = set()
        for c in enrolled_courses:
            for t in c.tags or []:
                if isinstance(t, str) and t.strip():
                    enrolled_tags_lower.add(t.strip().lower())

        # Candidate published courses excluding already enrolled
        cand_stmt = select(Course).where(Course.status == "published")
        if enrolled_ids:
            cand_stmt = cand_stmt.where(Course.id.not_in(list(enrolled_ids)))
        candidates = list(db.scalars(cand_stmt.order_by(Course.id.asc())).all())
        if not candidates:
            return RecommendCoursesResponse(items=[])

        cand_ids = [c.id for c in candidates]
        teachers_map = _get_course_teachers_map(db, cand_ids)

        # Global enrollment popularity per candidate course
        total_enrolled_map = {
            cid: int(cnt)
            for cid, cnt in db.execute(
                select(CourseEnrollment.course_id, func.count(CourseEnrollment.id))
                .where(
                    CourseEnrollment.course_id.in_(cand_ids),
                    CourseEnrollment.status == "enrolled",
                )
                .group_by(CourseEnrollment.course_id)
            ).all()
        }

        # Same-major enrollment popularity per candidate course (via students -> classes -> majors)
        stu_major_row = db.execute(
            select(Major.id, Major.name)
            .join(Classroom, Classroom.major_id == Major.id)
            .join(Student, Student.class_id == Classroom.id)
            .where(Student.user_id == student.id)
        ).first()
        student_major_id = stu_major_row[0] if stu_major_row else None
        student_major = (stu_major_row[1] if stu_major_row else "").strip()
        major_enrolled_map: dict[int, int] = {}
        if student_major_id is not None:
            major_enrolled_map = {
                cid: int(cnt)
                for cid, cnt in db.execute(
                    select(CourseEnrollment.course_id, func.count(CourseEnrollment.id))
                    .join(Student, Student.user_id == CourseEnrollment.student_id)
                    .join(Classroom, Classroom.id == Student.class_id)
                    .where(
                        CourseEnrollment.course_id.in_(cand_ids),
                        CourseEnrollment.status == "enrolled",
                        Classroom.major_id == student_major_id,
                    )
                    .group_by(CourseEnrollment.course_id)
                ).all()
            }

        max_major_enrolled = max((major_enrolled_map.get(c.id, 0) for c in candidates), default=0)
        max_total_enrolled = max((total_enrolled_map.get(c.id, 0) for c in candidates), default=0)

        scored_entries: list[tuple[tuple[float, int, int], RecommendedCourseItem]] = []

        for c in candidates:
            target_majors = [m.strip() for m in (c.target_majors or []) if isinstance(m, str) and m.strip()]
            c_tags = [t.strip() for t in (c.tags or []) if isinstance(t, str) and t.strip()]
            prereq_ids = [int(pid) for pid in (c.prerequisite_ids or []) if isinstance(pid, int)]

            # 1. Major match (weight 0.50)
            major_score = 0.0
            if student_major and target_majors:
                if student_major in target_majors:
                    major_score = 1.0
                elif any(student_major in tm or tm in student_major for tm in target_majors):
                    major_score = 0.6

            # 2. Tag & prerequisite relevance (weight 0.30)
            matched_prereq_titles = [
                enrolled_title_map[pid] for pid in prereq_ids if pid in enrolled_title_map
            ]
            matched_tags = [t for t in c_tags if t.lower() in enrolled_tags_lower]

            prereq_ratio = (len(matched_prereq_titles) / len(prereq_ids)) if prereq_ids else 0.0
            tag_ratio = (len(matched_tags) / len(c_tags)) if c_tags else 0.0

            if matched_prereq_titles and matched_tags:
                tag_prereq_score = min(1.0, 0.6 * prereq_ratio + 0.4 * tag_ratio)
            elif matched_prereq_titles:
                tag_prereq_score = prereq_ratio
            elif matched_tags:
                tag_prereq_score = tag_ratio
            else:
                tag_prereq_score = 0.0

            # 3. Same-major popularity normalized (weight 0.20)
            major_cnt = major_enrolled_map.get(c.id, 0)
            total_cnt = total_enrolled_map.get(c.id, 0)
            major_pop_norm = (major_cnt / max_major_enrolled) if max_major_enrolled > 0 else 0.0
            global_pop_norm = (total_cnt / max_total_enrolled) if max_total_enrolled > 0 else 0.0

            is_cold_start_item = (major_score == 0.0 and tag_prereq_score == 0.0)
            if is_cold_start_item:
                # Cold-start degradation: rank by global enrollment popularity
                raw_score = 0.20 * global_pop_norm
                reasons = f"全平台热门课程，当前已有 {total_cnt} 人选修"
            else:
                raw_score = 0.50 * major_score + 0.30 * tag_prereq_score + 0.20 * major_pop_norm
                reason_parts: list[str] = []
                if major_score > 0.0:
                    reason_parts.append(f"面向{student_major}专业核心/拓展培养方向")
                if tag_prereq_score > 0.0:
                    if matched_prereq_titles and matched_tags:
                        reason_parts.append(
                            f"衔接您已修课程《{matched_prereq_titles[0]}》或关注方向（{'、'.join(matched_tags)}）"
                        )
                    elif matched_prereq_titles:
                        prereq_str = "》《".join(matched_prereq_titles)
                        reason_parts.append(f"衔接您已修课程《{prereq_str}》或关注方向")
                    else:
                        reason_parts.append(
                            f"衔接您已修课程或关注方向（{'、'.join(matched_tags)}）"
                        )
                if major_cnt > 0:
                    reason_parts.append(f"同专业已有 {major_cnt} 人选修")
                reasons = "；".join(reason_parts)

            match_score = round(raw_score * 100.0, 1)
            item = RecommendedCourseItem(
                course_id=c.id,
                course_code=c.course_code,
                title=c.title,
                description=c.description,
                target_majors=target_majors,
                tags=c_tags,
                credit=float(c.credit),
                total_hours=c.total_hours,
                teachers=teachers_map.get(c.id, []),
                match_score=match_score,
                reasons=reasons,
                enrollment_status=status_map.get(c.id),
            )
            sort_key = (-match_score, -total_cnt, c.id)
            scored_entries.append((sort_key, item))

        scored_entries.sort(key=lambda pair: pair[0])
        return RecommendCoursesResponse(items=[item for _, item in scored_entries])
