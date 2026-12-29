from app.models.ai_note import AiChatMessage, AiChatSession, StudyNote
from app.models.base import Base
from app.models.course import (
    Chapter,
    CourseResource,
    KnowledgePoint,
    StudentResourceProgress,
)
from app.models.discussion import DiscussionReply, DiscussionTopic
from app.models.homework import AiGradingRecord, Homework, HomeworkSubmission
from app.models.quiz import (
    Question,
    Quiz,
    QuizAnswer,
    QuizAttempt,
    QuizQuestion,
    WrongQuestion,
)
from app.models.user import (
    Classroom,
    Course,
    CourseEnrollment,
    CourseTeacher,
    Major,
    Student,
    Teacher,
    User,
)

__all__ = [
    "Base",
    "Major",
    "Classroom",
    "User",
    "Student",
    "Teacher",
    "Course",
    "CourseTeacher",
    "CourseEnrollment",
    "Chapter",
    "KnowledgePoint",
    "CourseResource",
    "StudentResourceProgress",
    "Homework",
    "HomeworkSubmission",
    "AiGradingRecord",
    "Question",
    "Quiz",
    "QuizQuestion",
    "QuizAttempt",
    "QuizAnswer",
    "WrongQuestion",
    "DiscussionTopic",
    "DiscussionReply",
    "StudyNote",
    "AiChatSession",
    "AiChatMessage",
]
