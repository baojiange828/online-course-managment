import random
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.deps import verify_course_access
from app.core.exceptions import AppException, ErrorCode
from app.models.course import Chapter, KnowledgePoint
from app.models.quiz import (
    Question,
    Quiz,
    QuizAnswer,
    QuizAttempt,
    QuizQuestion,
    WrongQuestion,
)
from app.models.user import Classroom, Major, Student, User
from app.schemas.quiz import (
    QuestionCreate,
    QuestionUpdate,
    QuizAttemptGradeRequest,
    QuizAutoRuleItem,
    QuizCreate,
    QuizQuestionInput,
    QuizSubmitRequest,
    QuizUpdate,
)
from app.services.grade_service import recalc_course_final_scores


def _is_mysql_dialect(db: Session) -> bool:
    bind = db.get_bind()
    return bind is not None and bind.dialect.name == "mysql"


def _normalize_single_answer(val: Any) -> str:
    if isinstance(val, dict):
        val = val.get("answer", val.get("value", ""))
    elif isinstance(val, list) and len(val) == 1:
        val = val[0]
    if isinstance(val, bool):
        return "true" if val else "false"
    if val is None:
        return ""
    s = str(val).strip()
    low = s.lower()
    if low in ("true", "t", "1", "正确", "对", "yes"):
        return "true"
    if low in ("false", "f", "0", "错误", "错", "no"):
        return "false"
    return s.upper()


def _normalize_multi_answer(val: Any) -> set[str]:
    if isinstance(val, dict):
        val = val.get("answer", val.get("answers", []))
    if val is None:
        return set()
    if isinstance(val, str):
        parts = [p.strip().upper() for p in val.replace("，", ",").split(",") if p.strip()]
        return set(parts)
    if isinstance(val, (list, tuple, set)):
        return {str(x).strip().upper() for x in val if str(x).strip()}
    return {str(val).strip().upper()}


def _evaluate_objective_answer(question_type: str, expected: Any, student_ans: Any) -> bool:
    if question_type in ("single_choice", "true_false"):
        exp_norm = _normalize_single_answer(expected)
        stu_norm = _normalize_single_answer(student_ans)
        return bool(exp_norm) and exp_norm == stu_norm
    if question_type == "multi_choice":
        exp_set = _normalize_multi_answer(expected)
        stu_set = _normalize_multi_answer(student_ans)
        return bool(exp_set) and exp_set == stu_set
    return False


def _upsert_wrong_question_if_needed(
    db: Session,
    student_id: int,
    question: Question,
    wrong_answer: Any,
) -> None:
    """Mirror trg_quiz_answers_after_insert/update when running on non-MySQL (e.g. SQLite tests)."""
    if _is_mysql_dialect(db):
        return
    now = datetime.now()
    existing = db.scalar(
        select(WrongQuestion).where(
            WrongQuestion.student_id == student_id,
            WrongQuestion.question_id == question.id,
        )
    )
    if existing is None:
        db.add(
            WrongQuestion(
                student_id=student_id,
                course_id=question.course_id,
                knowledge_point_id=question.knowledge_point_id,
                question_id=question.id,
                source_type="quiz",
                last_wrong_answer_json=wrong_answer,
                wrong_count=1,
                is_mastered=False,
                last_wrong_at=now,
                updated_at=now,
            )
        )
    else:
        existing.last_wrong_answer_json = wrong_answer
        existing.wrong_count = int(existing.wrong_count or 0) + 1
        existing.is_mastered = False
        existing.last_wrong_at = now
        existing.updated_at = now


def _validate_question_payload(
    question_type: str,
    options_json: list[dict[str, Any]] | None,
    answer_json: Any,
) -> tuple[list[dict[str, Any]] | None, Any]:
    if question_type in ("single_choice", "multi_choice"):
        if not options_json or len(options_json) < 2:
            raise AppException(ErrorCode.PARAM_INVALID, "选择题至少需要配置 2 个选项")
        clean_opts = []
        valid_keys = set()
        for idx, opt in enumerate(options_json):
            key = str(opt.get("key") or chr(65 + idx)).strip().upper()
            text = str(opt.get("text") or "").strip()
            if not text:
                raise AppException(ErrorCode.PARAM_INVALID, f"选项 {key} 内容不能为空")
            clean_opts.append({"key": key, "text": text})
            valid_keys.add(key)
        if question_type == "single_choice":
            ans_key = _normalize_single_answer(answer_json)
            if ans_key not in valid_keys:
                raise AppException(ErrorCode.PARAM_INVALID, "单选题标准答案必须是有效的选项字母")
            return clean_opts, ans_key
        ans_keys = sorted(_normalize_multi_answer(answer_json))
        if len(ans_keys) < 1 or not set(ans_keys).issubset(valid_keys):
            raise AppException(ErrorCode.PARAM_INVALID, "多选题请至少选择一个有效标准答案选项")
        return clean_opts, ans_keys

    if question_type == "true_false":
        ans_norm = _normalize_single_answer(answer_json)
        if ans_norm not in ("true", "false"):
            raise AppException(ErrorCode.PARAM_INVALID, "判断题标准答案必须为 正确(true) 或 错误(false)")
        opts = [
            {"key": "true", "text": "正确"},
            {"key": "false", "text": "错误"},
        ]
        return opts, (ans_norm == "true")

    # short_answer
    ans_str = (
        str(answer_json.get("answer", "")).strip()
        if isinstance(answer_json, dict)
        else str(answer_json or "").strip()
    )
    if not ans_str:
        raise AppException(ErrorCode.PARAM_INVALID, "简答题参考答案不能为空")
    return None, ans_str


def _serialize_question(
    q: Question,
    ch_map: dict[int, str],
    kp_map: dict[int, str],
    include_answer: bool = True,
) -> dict[str, Any]:
    data: dict[str, Any] = {
        "id": q.id,
        "course_id": q.course_id,
        "chapter_id": q.chapter_id,
        "chapter_title": ch_map.get(q.chapter_id),
        "knowledge_point_id": q.knowledge_point_id,
        "knowledge_point_name": kp_map.get(q.knowledge_point_id),
        "question_type": q.question_type,
        "stem": q.stem,
        "options_json": q.options_json,
        "difficulty": q.difficulty,
        "created_by": q.created_by,
        "created_at": q.created_at,
        "updated_at": q.updated_at,
    }
    if include_answer:
        data["answer_json"] = q.answer_json
        data["analysis"] = q.analysis
    return data


class QuizService:
    # ------------------------- Question Bank -------------------------
    @staticmethod
    def list_questions(
        db: Session,
        course_id: int,
        user: User,
        chapter_id: int | None = None,
        knowledge_point_id: int | None = None,
        question_type: str | None = None,
        difficulty: str | None = None,
        keyword: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> dict[str, Any]:
        verify_course_access(db, user, course_id, require_manage=True)
        stmt = select(Question).where(Question.course_id == course_id)
        if chapter_id is not None:
            stmt = stmt.where(Question.chapter_id == chapter_id)
        if knowledge_point_id is not None:
            stmt = stmt.where(Question.knowledge_point_id == knowledge_point_id)
        if question_type:
            stmt = stmt.where(Question.question_type == question_type)
        if difficulty:
            stmt = stmt.where(Question.difficulty == difficulty)
        if keyword and keyword.strip():
            stmt = stmt.where(Question.stem.ilike(f"%{keyword.strip()}%"))

        total = int(db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
        rows = list(
            db.scalars(
                stmt.order_by(Question.id.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            ).all()
        )
        ch_map = {
            c.id: c.title
            for c in db.scalars(select(Chapter).where(Chapter.course_id == course_id)).all()
        }
        kp_map = {
            k.id: k.name
            for k in db.scalars(
                select(KnowledgePoint).where(KnowledgePoint.course_id == course_id)
            ).all()
        }
        return {
            "items": [_serialize_question(q, ch_map, kp_map, include_answer=True) for q in rows],
            "total": total,
            "page": page,
            "page_size": page_size,
        }

    @staticmethod
    def create_question(
        db: Session,
        course_id: int,
        payload: QuestionCreate,
        teacher: User,
    ) -> dict[str, Any]:
        verify_course_access(db, teacher, course_id, require_manage=True)
        ch = db.get(Chapter, payload.chapter_id)
        if ch is None or ch.course_id != course_id:
            raise AppException(ErrorCode.PARAM_INVALID, "所选章节不存在或不属于当前课程")
        kp = db.get(KnowledgePoint, payload.knowledge_point_id)
        if kp is None or kp.course_id != course_id:
            raise AppException(ErrorCode.PARAM_INVALID, "所选知识点不存在或不属于当前课程")

        opts, ans = _validate_question_payload(
            payload.question_type, payload.options_json, payload.answer_json
        )
        q = Question(
            course_id=course_id,
            chapter_id=payload.chapter_id,
            knowledge_point_id=payload.knowledge_point_id,
            question_type=payload.question_type,
            stem=payload.stem,
            options_json=opts,
            answer_json=ans,
            analysis=(payload.analysis or "").strip() or None,
            difficulty=payload.difficulty,
            created_by=teacher.id,
        )
        db.add(q)
        db.commit()
        db.refresh(q)
        return _serialize_question(q, {ch.id: ch.title}, {kp.id: kp.name}, include_answer=True)

    @staticmethod
    def update_question(
        db: Session,
        question_id: int,
        payload: QuestionUpdate,
        teacher: User,
    ) -> dict[str, Any]:
        q = db.get(Question, question_id)
        if q is None:
            raise AppException(ErrorCode.NOT_FOUND, "目标题目不存在")
        verify_course_access(db, teacher, q.course_id, require_manage=True)

        data = payload.model_dump(exclude_unset=True)
        if "chapter_id" in data and data["chapter_id"] is not None:
            ch = db.get(Chapter, data["chapter_id"])
            if ch is None or ch.course_id != q.course_id:
                raise AppException(ErrorCode.PARAM_INVALID, "所选章节不存在或不属于当前课程")
            q.chapter_id = data["chapter_id"]
        if "knowledge_point_id" in data and data["knowledge_point_id"] is not None:
            kp = db.get(KnowledgePoint, data["knowledge_point_id"])
            if kp is None or kp.course_id != q.course_id:
                raise AppException(ErrorCode.PARAM_INVALID, "所选知识点不存在或不属于当前课程")
            q.knowledge_point_id = data["knowledge_point_id"]

        new_type = data.get("question_type", q.question_type)
        new_opts = data.get("options_json", q.options_json)
        new_ans = data.get("answer_json", q.answer_json)
        opts, ans = _validate_question_payload(new_type, new_opts, new_ans)

        q.question_type = new_type
        q.options_json = opts
        q.answer_json = ans
        if "stem" in data and data["stem"] is not None:
            q.stem = data["stem"].strip()
        if "analysis" in data:
            q.analysis = (data["analysis"] or "").strip() or None
        if "difficulty" in data and data["difficulty"] is not None:
            q.difficulty = data["difficulty"]
        q.updated_at = datetime.now()

        db.commit()
        db.refresh(q)
        ch = db.get(Chapter, q.chapter_id)
        kp = db.get(KnowledgePoint, q.knowledge_point_id)
        return _serialize_question(
            q,
            {ch.id: ch.title} if ch else {},
            {kp.id: kp.name} if kp else {},
            include_answer=True,
        )

    @staticmethod
    def delete_question(db: Session, question_id: int, teacher: User) -> None:
        q = db.get(Question, question_id)
        if q is None:
            raise AppException(ErrorCode.NOT_FOUND, "目标题目不存在")
        verify_course_access(db, teacher, q.course_id, require_manage=True)
        db.delete(q)
        db.commit()

    # ------------------------- Quizzes -------------------------
    @staticmethod
    def auto_select_questions(
        db: Session,
        course_id: int,
        rules: list[QuizAutoRuleItem],
        teacher: User,
    ) -> list[dict[str, Any]]:
        verify_course_access(db, teacher, course_id, require_manage=True)
        ch_map = {
            c.id: c.title
            for c in db.scalars(select(Chapter).where(Chapter.course_id == course_id)).all()
        }
        kp_map = {
            k.id: k.name
            for k in db.scalars(
                select(KnowledgePoint).where(KnowledgePoint.course_id == course_id)
            ).all()
        }

        selected_ids: set[int] = set()
        picked: list[dict[str, Any]] = []
        sort_idx = 1
        type_labels = {
            "single_choice": "单选题",
            "multi_choice": "多选题",
            "true_false": "判断题",
            "short_answer": "简答题",
        }

        for rule in rules:
            stmt = select(Question).where(Question.course_id == course_id)
            if rule.question_type:
                stmt = stmt.where(Question.question_type == rule.question_type)
            if rule.difficulty:
                stmt = stmt.where(Question.difficulty == rule.difficulty)
            if rule.knowledge_point_ids:
                stmt = stmt.where(Question.knowledge_point_id.in_(rule.knowledge_point_ids))
            candidates = [q for q in db.scalars(stmt).all() if q.id not in selected_ids]
            if len(candidates) < rule.count:
                q_label = (
                    type_labels.get(rule.question_type, rule.question_type)
                    if rule.question_type
                    else "题目"
                )
                raise AppException(
                    ErrorCode.PARAM_INVALID,
                    f"题库中符合条件的{q_label}不足：需要 {rule.count} 道，当前仅有 {len(candidates)} 道",
                )
            chosen = random.sample(candidates, rule.count)
            for q in chosen:
                selected_ids.add(q.id)
                picked.append(
                    {
                        "question_id": q.id,
                        "score": float(rule.score_per_question),
                        "sort_order": sort_idx,
                        "question": _serialize_question(q, ch_map, kp_map, include_answer=True),
                    }
                )
                sort_idx += 1
        return picked

    @staticmethod
    def _resolve_quiz_questions(
        db: Session,
        course_id: int,
        questions_in: list[QuizQuestionInput] | None,
        auto_rules: list[QuizAutoRuleItem] | None,
        teacher: User,
    ) -> list[tuple[int, Decimal, int]]:
        resolved: list[tuple[int, Decimal, int]] = []
        if questions_in:
            seen: set[int] = set()
            q_ids = [item.question_id for item in questions_in]
            valid_qs = {
                q.id: q
                for q in db.scalars(
                    select(Question).where(Question.course_id == course_id, Question.id.in_(q_ids))
                ).all()
            }
            for idx, item in enumerate(questions_in, start=1):
                if item.question_id not in valid_qs:
                    raise AppException(
                        ErrorCode.PARAM_INVALID, f"题目 ID {item.question_id} 不存在或不属于当前课程"
                    )
                if item.question_id in seen:
                    continue
                seen.add(item.question_id)
                resolved.append(
                    (item.question_id, Decimal(f"{item.score:.2f}"), item.sort_order or idx)
                )
        elif auto_rules:
            picked = QuizService.auto_select_questions(db, course_id, auto_rules, teacher)
            for p in picked:
                resolved.append((p["question_id"], Decimal(f"{p['score']:.2f}"), p["sort_order"]))
        else:
            raise AppException(ErrorCode.PARAM_INVALID, "请至少选择一道题目或配置自动组卷规则")

        if not resolved:
            raise AppException(ErrorCode.PARAM_INVALID, "试卷题目列表不能为空")
        return resolved

    @staticmethod
    def list_quizzes(db: Session, course_id: int, user: User) -> list[dict[str, Any]]:
        verify_course_access(db, user, course_id, require_manage=False)
        is_manager = user.role in ("teacher", "admin")
        stmt = select(Quiz).where(Quiz.course_id == course_id)
        if not is_manager:
            stmt = stmt.where(Quiz.status != "draft")
        quizzes = list(db.scalars(stmt.order_by(Quiz.start_at.desc(), Quiz.id.desc())).all())
        if not quizzes:
            return []

        q_ids = [q.id for q in quizzes]
        ch_map = {
            c.id: c.title
            for c in db.scalars(select(Chapter).where(Chapter.course_id == course_id)).all()
        }
        q_count_map = dict(
            db.execute(
                select(QuizQuestion.quiz_id, func.count(QuizQuestion.id))
                .where(QuizQuestion.quiz_id.in_(q_ids))
                .group_by(QuizQuestion.quiz_id)
            ).all()
        )

        now = datetime.now()
        result: list[dict[str, Any]] = []

        if is_manager:
            attempt_counts = dict(
                db.execute(
                    select(QuizAttempt.quiz_id, func.count(QuizAttempt.id))
                    .where(
                        QuizAttempt.quiz_id.in_(q_ids),
                        QuizAttempt.status.in_(["submitted", "graded"]),
                    )
                    .group_by(QuizAttempt.quiz_id)
                ).all()
            )
            pending_subj_counts = dict(
                db.execute(
                    select(QuizAttempt.quiz_id, func.count(QuizAttempt.id))
                    .where(
                        QuizAttempt.quiz_id.in_(q_ids),
                        QuizAttempt.status == "submitted",
                    )
                    .group_by(QuizAttempt.quiz_id)
                ).all()
            )
            for qz in quizzes:
                result.append(
                    {
                        "id": qz.id,
                        "course_id": qz.course_id,
                        "chapter_id": qz.chapter_id,
                        "chapter_title": ch_map.get(qz.chapter_id) if qz.chapter_id else None,
                        "title": qz.title,
                        "description": qz.description,
                        "start_at": qz.start_at,
                        "end_at": qz.end_at,
                        "duration_minutes": qz.duration_minutes,
                        "total_score": float(qz.total_score),
                        "max_attempts": qz.max_attempts,
                        "status": qz.status,
                        "question_count": int(q_count_map.get(qz.id, 0)),
                        "submitted_attempt_count": int(attempt_counts.get(qz.id, 0)),
                        "pending_review_count": int(pending_subj_counts.get(qz.id, 0)),
                        "created_at": qz.created_at,
                    }
                )
        else:
            atts_by_quiz: dict[int, list[QuizAttempt]] = {qid: [] for qid in q_ids}
            for att in db.scalars(
                select(QuizAttempt)
                .where(QuizAttempt.quiz_id.in_(q_ids), QuizAttempt.student_id == user.id)
                .order_by(QuizAttempt.attempt_no.desc())
            ).all():
                atts_by_quiz[att.quiz_id].append(att)

            for qz in quizzes:
                atts = atts_by_quiz.get(qz.id, [])
                active_att = next((a for a in atts if a.status == "in_progress"), None)
                finished_atts = [a for a in atts if a.status in ("submitted", "graded")]
                graded_atts = [a for a in atts if a.status == "graded"]
                best_score = (
                    max(float(a.total_score) for a in graded_atts) if graded_atts else None
                )
                in_window = qz.status == "published" and qz.start_at <= now <= qz.end_at
                can_start = in_window and (
                    active_att is not None or len(atts) < qz.max_attempts
                )
                result.append(
                    {
                        "id": qz.id,
                        "course_id": qz.course_id,
                        "chapter_id": qz.chapter_id,
                        "chapter_title": ch_map.get(qz.chapter_id) if qz.chapter_id else None,
                        "title": qz.title,
                        "description": qz.description,
                        "start_at": qz.start_at,
                        "end_at": qz.end_at,
                        "duration_minutes": qz.duration_minutes,
                        "total_score": float(qz.total_score),
                        "max_attempts": qz.max_attempts,
                        "status": qz.status,
                        "question_count": int(q_count_map.get(qz.id, 0)),
                        "used_attempts": len(atts),
                        "finished_attempts": len(finished_atts),
                        "active_attempt_id": active_att.id if active_att else None,
                        "latest_attempt_id": atts[0].id if atts else None,
                        "latest_status": atts[0].status if atts else None,
                        "best_score": best_score,
                        "can_start": can_start,
                        "is_not_started_yet": now < qz.start_at,
                        "is_ended": qz.status == "closed" or now > qz.end_at,
                        "created_at": qz.created_at,
                    }
                )
        return result

    @staticmethod
    def get_quiz_detail(db: Session, quiz_id: int, user: User) -> dict[str, Any]:
        qz = db.get(Quiz, quiz_id)
        if qz is None:
            raise AppException(ErrorCode.NOT_FOUND, "目标测验不存在")
        verify_course_access(db, user, qz.course_id, require_manage=False)
        is_manager = user.role in ("teacher", "admin")
        if not is_manager and qz.status == "draft":
            raise AppException(ErrorCode.FORBIDDEN, "该测验尚未发布")

        ch_map = {
            c.id: c.title
            for c in db.scalars(select(Chapter).where(Chapter.course_id == qz.course_id)).all()
        }
        kp_map = {
            k.id: k.name
            for k in db.scalars(
                select(KnowledgePoint).where(KnowledgePoint.course_id == qz.course_id)
            ).all()
        }
        qq_rows = db.execute(
            select(QuizQuestion, Question)
            .join(Question, Question.id == QuizQuestion.question_id)
            .where(QuizQuestion.quiz_id == qz.id)
            .order_by(QuizQuestion.sort_order.asc(), QuizQuestion.id.asc())
        ).all()

        questions_out = [
            {
                "quiz_question_id": qq.id,
                "question_id": q.id,
                "score": float(qq.score),
                "sort_order": qq.sort_order,
                **_serialize_question(q, ch_map, kp_map, include_answer=is_manager),
            }
            for qq, q in qq_rows
        ]
        return {
            "id": qz.id,
            "course_id": qz.course_id,
            "chapter_id": qz.chapter_id,
            "chapter_title": ch_map.get(qz.chapter_id) if qz.chapter_id else None,
            "title": qz.title,
            "description": qz.description,
            "start_at": qz.start_at,
            "end_at": qz.end_at,
            "duration_minutes": qz.duration_minutes,
            "total_score": float(qz.total_score),
            "max_attempts": qz.max_attempts,
            "status": qz.status,
            "question_count": len(questions_out),
            "questions": questions_out,
            "created_at": qz.created_at,
        }

    @staticmethod
    def create_quiz(
        db: Session,
        course_id: int,
        payload: QuizCreate,
        teacher: User,
    ) -> dict[str, Any]:
        verify_course_access(db, teacher, course_id, require_manage=True)
        start_at = payload.start_at.replace(tzinfo=None)
        end_at = payload.end_at.replace(tzinfo=None)
        if end_at <= start_at:
            raise AppException(ErrorCode.PARAM_INVALID, "测验截止时间必须晚于开始时间")

        if payload.chapter_id is not None:
            ch = db.get(Chapter, payload.chapter_id)
            if ch is None or ch.course_id != course_id:
                raise AppException(ErrorCode.PARAM_INVALID, "所选章节不存在或不属于当前课程")

        resolved = QuizService._resolve_quiz_questions(
            db, course_id, payload.questions, payload.auto_rules, teacher
        )
        total_score = sum((item[1] for item in resolved), Decimal("0.00"))

        qz = Quiz(
            course_id=course_id,
            chapter_id=payload.chapter_id,
            title=payload.title,
            description=(payload.description or "").strip() or None,
            start_at=start_at,
            end_at=end_at,
            duration_minutes=payload.duration_minutes,
            total_score=total_score,
            max_attempts=payload.max_attempts,
            status=payload.status,
            created_by=teacher.id,
        )
        db.add(qz)
        db.flush()

        for q_id, sc, order_no in resolved:
            db.add(QuizQuestion(quiz_id=qz.id, question_id=q_id, score=sc, sort_order=order_no))

        db.commit()
        return QuizService.get_quiz_detail(db, qz.id, teacher)

    @staticmethod
    def update_quiz(
        db: Session,
        quiz_id: int,
        payload: QuizUpdate,
        teacher: User,
    ) -> dict[str, Any]:
        qz = db.get(Quiz, quiz_id)
        if qz is None:
            raise AppException(ErrorCode.NOT_FOUND, "目标测验不存在")
        verify_course_access(db, teacher, qz.course_id, require_manage=True)

        data = payload.model_dump(exclude_unset=True)
        if "chapter_id" in data and data["chapter_id"] is not None:
            ch = db.get(Chapter, data["chapter_id"])
            if ch is None or ch.course_id != qz.course_id:
                raise AppException(ErrorCode.PARAM_INVALID, "所选章节不存在或不属于当前课程")
            qz.chapter_id = data["chapter_id"]
        elif "chapter_id" in data and data["chapter_id"] is None:
            qz.chapter_id = None

        if "title" in data and data["title"] is not None:
            qz.title = data["title"].strip()
        if "description" in data:
            qz.description = (data["description"] or "").strip() or None
        if "start_at" in data and data["start_at"] is not None:
            qz.start_at = data["start_at"].replace(tzinfo=None)
        if "end_at" in data and data["end_at"] is not None:
            qz.end_at = data["end_at"].replace(tzinfo=None)
        if qz.end_at <= qz.start_at:
            raise AppException(ErrorCode.PARAM_INVALID, "测验截止时间必须晚于开始时间")
        if "duration_minutes" in data and data["duration_minutes"] is not None:
            qz.duration_minutes = data["duration_minutes"]
        if "max_attempts" in data and data["max_attempts"] is not None:
            qz.max_attempts = data["max_attempts"]
        if "status" in data and data["status"] is not None:
            qz.status = data["status"]

        if "questions" in data and payload.questions is not None:
            has_attempts = db.scalar(
                select(func.count(QuizAttempt.id)).where(QuizAttempt.quiz_id == qz.id)
            )
            if has_attempts and int(has_attempts) > 0:
                raise AppException(
                    ErrorCode.PARAM_INVALID, "已有学生开始作答，禁止修改试卷题目构成"
                )
            resolved = QuizService._resolve_quiz_questions(
                db, qz.course_id, payload.questions, None, teacher
            )
            for old_qq in db.scalars(
                select(QuizQuestion).where(QuizQuestion.quiz_id == qz.id)
            ).all():
                db.delete(old_qq)
            db.flush()
            total_score = sum((item[1] for item in resolved), Decimal("0.00"))
            qz.total_score = total_score
            for q_id, sc, order_no in resolved:
                db.add(QuizQuestion(quiz_id=qz.id, question_id=q_id, score=sc, sort_order=order_no))

        qz.updated_at = datetime.now()
        db.commit()
        return QuizService.get_quiz_detail(db, qz.id, teacher)

    @staticmethod
    def delete_quiz(db: Session, quiz_id: int, teacher: User) -> None:
        qz = db.get(Quiz, quiz_id)
        if qz is None:
            raise AppException(ErrorCode.NOT_FOUND, "目标测验不存在")
        verify_course_access(db, teacher, qz.course_id, require_manage=True)
        course_id = qz.course_id
        db.delete(qz)
        db.flush()
        recalc_course_final_scores(db, course_id)
        db.commit()

    # ------------------------- Attempts & Grading -------------------------
    @staticmethod
    def _build_attempt_detail(
        db: Session,
        att: QuizAttempt,
        qz: Quiz,
        include_answers_and_analysis: bool,
    ) -> dict[str, Any]:
        ch_map = {
            c.id: c.title
            for c in db.scalars(select(Chapter).where(Chapter.course_id == qz.course_id)).all()
        }
        kp_map = {
            k.id: k.name
            for k in db.scalars(
                select(KnowledgePoint).where(KnowledgePoint.course_id == qz.course_id)
            ).all()
        }
        qq_rows = db.execute(
            select(QuizQuestion, Question)
            .join(Question, Question.id == QuizQuestion.question_id)
            .where(QuizQuestion.quiz_id == qz.id)
            .order_by(QuizQuestion.sort_order.asc(), QuizQuestion.id.asc())
        ).all()
        ans_map = {
            a.question_id: a
            for a in db.scalars(
                select(QuizAnswer).where(QuizAnswer.attempt_id == att.id)
            ).all()
        }

        deadline_by_duration = att.started_at + timedelta(minutes=qz.duration_minutes)
        effective_deadline = min(deadline_by_duration, qz.end_at)
        remaining_seconds = max(0, int((effective_deadline - datetime.now()).total_seconds()))

        stu = db.get(Student, att.student_id)
        usr = db.get(User, att.student_id)
        cls = db.get(Classroom, stu.class_id) if stu else None

        questions_out = []
        for qq, q in qq_rows:
            ans = ans_map.get(q.id)
            item = {
                "question_id": q.id,
                "score": float(qq.score),
                "sort_order": qq.sort_order,
                "question_type": q.question_type,
                "stem": q.stem,
                "options_json": q.options_json,
                "difficulty": q.difficulty,
                "chapter_title": ch_map.get(q.chapter_id),
                "knowledge_point_name": kp_map.get(q.knowledge_point_id),
                "student_answer_json": ans.student_answer_json if ans else None,
            }
            if include_answers_and_analysis:
                item["answer_json"] = q.answer_json
                item["analysis"] = q.analysis
                item["is_correct"] = ans.is_correct if ans else None
                item["earned_score"] = float(ans.score) if ans else 0.0
                item["teacher_feedback"] = ans.teacher_feedback if ans else None
            questions_out.append(item)

        return {
            "id": att.id,
            "quiz_id": qz.id,
            "course_id": qz.course_id,
            "quiz_title": qz.title,
            "quiz_total_score": float(qz.total_score),
            "duration_minutes": qz.duration_minutes,
            "student_id": att.student_id,
            "student_no": stu.student_no if stu else "",
            "student_name": usr.real_name if usr else "",
            "class_name": cls.name if cls else "",
            "attempt_no": att.attempt_no,
            "status": att.status,
            "objective_score": float(att.objective_score),
            "subjective_score": float(att.subjective_score),
            "total_score": float(att.total_score),
            "started_at": att.started_at,
            "submitted_at": att.submitted_at,
            "graded_at": att.graded_at,
            "remaining_seconds": remaining_seconds if att.status == "in_progress" else 0,
            "questions": questions_out,
        }

    @staticmethod
    def start_quiz_attempt(db: Session, quiz_id: int, student: User) -> dict[str, Any]:
        qz = db.get(Quiz, quiz_id)
        if qz is None:
            raise AppException(ErrorCode.NOT_FOUND, "目标测验不存在")
        verify_course_access(db, student, qz.course_id, require_manage=False)
        if qz.status != "published":
            raise AppException(ErrorCode.PARAM_INVALID, "当前测验未开放作答")

        now = datetime.now()
        if now < qz.start_at:
            raise AppException(ErrorCode.PARAM_INVALID, "测验尚未到达开始时间")

        existing_atts = list(
            db.scalars(
                select(QuizAttempt)
                .where(QuizAttempt.quiz_id == qz.id, QuizAttempt.student_id == student.id)
                .order_by(QuizAttempt.attempt_no.asc())
            ).all()
        )
        # Resume existing in-progress attempt first (even if time just hit 0, so client can auto-submit saved draft)
        active = next((a for a in existing_atts if a.status == "in_progress"), None)
        if active is not None:
            return QuizService._build_attempt_detail(
                db, active, qz, include_answers_and_analysis=False
            )

        if now > qz.end_at:
            raise AppException(ErrorCode.PARAM_INVALID, "测验已超过截止时间，无法开始作答")

        if len(existing_atts) >= qz.max_attempts:
            raise AppException(
                ErrorCode.QUIZ_MAX_ATTEMPTS,
                f"已达到本次测验允许的最大作答次数（{qz.max_attempts} 次）",
            )

        next_no = (existing_atts[-1].attempt_no + 1) if existing_atts else 1
        att = QuizAttempt(
            quiz_id=qz.id,
            student_id=student.id,
            attempt_no=next_no,
            status="in_progress",
            started_at=now,
        )
        db.add(att)
        db.commit()
        db.refresh(att)
        return QuizService._build_attempt_detail(db, att, qz, include_answers_and_analysis=False)

    @staticmethod
    def save_quiz_attempt_draft(
        db: Session,
        attempt_id: int,
        payload: QuizSubmitRequest,
        student: User,
    ) -> dict[str, Any]:
        """Persist in-progress student answers as draft without grading or triggering wrong_questions."""
        att = db.get(QuizAttempt, attempt_id)
        if att is None:
            raise AppException(ErrorCode.NOT_FOUND, "测验作答记录不存在")
        if att.student_id != student.id:
            raise AppException(ErrorCode.FORBIDDEN, "无权暂存其他同学的测验答卷")
        if att.status != "in_progress":
            return {"attempt_id": att.id, "saved_count": 0, "status": att.status}

        valid_qids = set(
            db.scalars(
                select(QuizQuestion.question_id).where(QuizQuestion.quiz_id == att.quiz_id)
            ).all()
        )
        existing_map = {
            a.question_id: a
            for a in db.scalars(
                select(QuizAnswer).where(QuizAnswer.attempt_id == att.id)
            ).all()
        }
        now = datetime.now()
        saved = 0
        for item in payload.answers:
            if item.question_id not in valid_qids:
                continue
            existing_ans = existing_map.get(item.question_id)
            if existing_ans is None:
                db.add(
                    QuizAnswer(
                        attempt_id=att.id,
                        question_id=item.question_id,
                        student_answer_json=item.answer,
                        is_correct=None,
                        score=Decimal("0.00"),
                    )
                )
            else:
                existing_ans.student_answer_json = item.answer
                existing_ans.updated_at = now
            saved += 1

        db.commit()
        return {"attempt_id": att.id, "saved_count": saved, "status": att.status}

    @staticmethod
    def submit_quiz_attempt(
        db: Session,
        attempt_id: int,
        payload: QuizSubmitRequest,
        student: User,
    ) -> dict[str, Any]:
        att = db.get(QuizAttempt, attempt_id)
        if att is None:
            raise AppException(ErrorCode.NOT_FOUND, "测验作答记录不存在")
        if att.student_id != student.id:
            raise AppException(ErrorCode.FORBIDDEN, "无权提交其他同学的测验答卷")
        if att.status != "in_progress":
            raise AppException(ErrorCode.PARAM_INVALID, "该答卷已提交，请勿重复交卷")

        qz = db.get(Quiz, att.quiz_id)
        if qz is None:
            raise AppException(ErrorCode.NOT_FOUND, "所属测验不存在")

        qq_rows = db.execute(
            select(QuizQuestion, Question)
            .join(Question, Question.id == QuizQuestion.question_id)
            .where(QuizQuestion.quiz_id == qz.id)
            .order_by(QuizQuestion.sort_order.asc())
        ).all()
        ans_input_map = {item.question_id: item.answer for item in payload.answers}

        obj_score = Decimal("0.00")
        pending_subjective = 0
        now = datetime.now()

        for qq, q in qq_rows:
            stu_ans = ans_input_map.get(q.id)
            existing_ans = db.scalar(
                select(QuizAnswer).where(
                    QuizAnswer.attempt_id == att.id,
                    QuizAnswer.question_id == q.id,
                )
            )
            if q.question_type in ("single_choice", "multi_choice", "true_false"):
                is_right = _evaluate_objective_answer(q.question_type, q.answer_json, stu_ans)
                earned = qq.score if is_right else Decimal("0.00")
                obj_score += earned
                if existing_ans is None:
                    db.add(
                        QuizAnswer(
                            attempt_id=att.id,
                            question_id=q.id,
                            student_answer_json=stu_ans,
                            is_correct=is_right,
                            score=earned,
                        )
                    )
                else:
                    existing_ans.student_answer_json = stu_ans
                    existing_ans.is_correct = is_right
                    existing_ans.score = earned
                    existing_ans.updated_at = now
                if not is_right:
                    _upsert_wrong_question_if_needed(db, student.id, q, stu_ans)
            else:
                pending_subjective += 1
                if existing_ans is None:
                    db.add(
                        QuizAnswer(
                            attempt_id=att.id,
                            question_id=q.id,
                            student_answer_json=stu_ans,
                            is_correct=None,
                            score=Decimal("0.00"),
                        )
                    )
                else:
                    existing_ans.student_answer_json = stu_ans
                    existing_ans.is_correct = None
                    existing_ans.score = Decimal("0.00")
                    existing_ans.updated_at = now

        att.objective_score = obj_score
        att.subjective_score = Decimal("0.00")
        att.total_score = obj_score
        att.submitted_at = now
        if pending_subjective == 0:
            att.status = "graded"
            att.graded_at = now
        else:
            att.status = "submitted"

        db.flush()
        if att.status == "graded":
            recalc_course_final_scores(db, qz.course_id)
        db.commit()
        db.refresh(att)
        return QuizService._build_attempt_detail(db, att, qz, include_answers_and_analysis=True)

    @staticmethod
    def list_quiz_attempts(db: Session, quiz_id: int, user: User) -> list[dict[str, Any]]:
        qz = db.get(Quiz, quiz_id)
        if qz is None:
            raise AppException(ErrorCode.NOT_FOUND, "目标测验不存在")
        verify_course_access(db, user, qz.course_id, require_manage=False)
        is_manager = user.role in ("teacher", "admin")

        stmt = (
            select(QuizAttempt, Student, User, Classroom, Major)
            .join(Student, Student.user_id == QuizAttempt.student_id)
            .join(User, User.id == Student.user_id)
            .join(Classroom, Classroom.id == Student.class_id)
            .join(Major, Major.id == Classroom.major_id)
            .where(QuizAttempt.quiz_id == qz.id)
        )
        if not is_manager:
            stmt = stmt.where(QuizAttempt.student_id == user.id)
        rows = db.execute(
            stmt.order_by(QuizAttempt.submitted_at.desc(), QuizAttempt.id.desc())
        ).all()

        att_ids = [r[0].id for r in rows]
        pending_subj_map: dict[int, int] = {}
        if att_ids:
            pending_subj_map = dict(
                db.execute(
                    select(QuizAnswer.attempt_id, func.count(QuizAnswer.id))
                    .join(Question, Question.id == QuizAnswer.question_id)
                    .where(
                        QuizAnswer.attempt_id.in_(att_ids),
                        Question.question_type == "short_answer",
                        QuizAnswer.is_correct.is_(None),
                    )
                    .group_by(QuizAnswer.attempt_id)
                ).all()
            )

        return [
            {
                "id": att.id,
                "quiz_id": att.quiz_id,
                "student_id": att.student_id,
                "student_no": stu.student_no,
                "student_name": usr.real_name,
                "major_name": maj.name,
                "class_id": cls.id,
                "class_name": cls.name,
                "attempt_no": att.attempt_no,
                "status": att.status,
                "objective_score": float(att.objective_score),
                "subjective_score": float(att.subjective_score),
                "total_score": float(att.total_score),
                "pending_subjective_count": int(pending_subj_map.get(att.id, 0)),
                "started_at": att.started_at,
                "submitted_at": att.submitted_at,
                "graded_at": att.graded_at,
            }
            for att, stu, usr, cls, maj in rows
        ]

    @staticmethod
    def get_attempt_detail(db: Session, attempt_id: int, user: User) -> dict[str, Any]:
        att = db.get(QuizAttempt, attempt_id)
        if att is None:
            raise AppException(ErrorCode.NOT_FOUND, "测验答卷不存在")
        qz = db.get(Quiz, att.quiz_id)
        if qz is None:
            raise AppException(ErrorCode.NOT_FOUND, "所属测验不存在")
        verify_course_access(db, user, qz.course_id, require_manage=False)
        is_manager = user.role in ("teacher", "admin")
        if not is_manager and att.student_id != user.id:
            raise AppException(ErrorCode.FORBIDDEN, "无权查看其他同学的答卷")
        include_answers = is_manager or att.status in ("submitted", "graded")
        return QuizService._build_attempt_detail(
            db, att, qz, include_answers_and_analysis=include_answers
        )

    @staticmethod
    def grade_quiz_attempt(
        db: Session,
        attempt_id: int,
        payload: QuizAttemptGradeRequest,
        teacher: User,
    ) -> dict[str, Any]:
        att = db.get(QuizAttempt, attempt_id)
        if att is None:
            raise AppException(ErrorCode.NOT_FOUND, "测验答卷不存在")
        qz = db.get(Quiz, att.quiz_id)
        if qz is None:
            raise AppException(ErrorCode.NOT_FOUND, "所属测验不存在")
        verify_course_access(db, teacher, qz.course_id, require_manage=True)
        if att.status == "in_progress":
            raise AppException(ErrorCode.PARAM_INVALID, "学生尚未交卷，暂不能评阅")

        qq_map = {
            qq.question_id: qq
            for qq in db.scalars(select(QuizQuestion).where(QuizQuestion.quiz_id == qz.id)).all()
        }
        q_map = {
            q.id: q
            for q in db.scalars(
                select(Question).where(Question.id.in_(list(qq_map.keys())))
            ).all()
        }
        now = datetime.now()

        for item in payload.items:
            qq = qq_map.get(item.question_id)
            q = q_map.get(item.question_id)
            if qq is None or q is None:
                raise AppException(ErrorCode.PARAM_INVALID, f"题目 ID {item.question_id} 不在当前试卷中")
            if item.score > float(qq.score):
                raise AppException(
                    ErrorCode.PARAM_INVALID,
                    f"题目得分不能超过该题满分 {float(qq.score):g} 分",
                )
            is_right = (
                item.is_correct
                if item.is_correct is not None
                else (item.score >= float(qq.score) * 0.6)
            )
            ans = db.scalar(
                select(QuizAnswer).where(
                    QuizAnswer.attempt_id == att.id,
                    QuizAnswer.question_id == q.id,
                )
            )
            if ans is None:
                ans = QuizAnswer(
                    attempt_id=att.id,
                    question_id=q.id,
                    student_answer_json=None,
                    is_correct=is_right,
                    score=Decimal(f"{item.score:.2f}"),
                    teacher_feedback=(item.teacher_feedback or "").strip() or None,
                )
                db.add(ans)
            else:
                ans.score = Decimal(f"{item.score:.2f}")
                ans.is_correct = is_right
                ans.teacher_feedback = (item.teacher_feedback or "").strip() or None
                ans.updated_at = now
            if not is_right:
                _upsert_wrong_question_if_needed(
                    db, att.student_id, q, ans.student_answer_json
                )

        db.flush()

        # Recalculate attempt totals (mirrors sp_recalc_quiz_attempt_score)
        all_ans = db.execute(
            select(QuizAnswer, Question)
            .join(Question, Question.id == QuizAnswer.question_id)
            .where(QuizAnswer.attempt_id == att.id)
        ).all()
        obj_sum = Decimal("0.00")
        subj_sum = Decimal("0.00")
        pending_subj = 0
        for a, q in all_ans:
            if q.question_type in ("single_choice", "multi_choice", "true_false"):
                obj_sum += Decimal(str(a.score))
            else:
                subj_sum += Decimal(str(a.score))
                if a.is_correct is None:
                    pending_subj += 1

        att.objective_score = obj_sum
        att.subjective_score = subj_sum
        att.total_score = obj_sum + subj_sum
        att.graded_by = teacher.id
        if pending_subj == 0:
            att.status = "graded"
            att.graded_at = now
        else:
            att.status = "submitted"

        db.flush()
        if att.status == "graded":
            recalc_course_final_scores(db, qz.course_id)
        db.commit()
        db.refresh(att)
        return QuizService._build_attempt_detail(db, att, qz, include_answers_and_analysis=True)
