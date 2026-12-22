"""Halaman pertama setelah masuk, berbeda untuk setiap peran."""

from fastapi import APIRouter, Request
from fastapi.responses import Response

from app.core.web import render
from app.modules.academics import service as academics
from app.modules.ai.factory import AI
from app.modules.auth.dependencies import DbSession, ReadyUser
from app.modules.inbox import service as inbox
from app.modules.materials import service as materials
from app.modules.quizzes import service as quizzes
from app.modules.tutor import service as tutor
from app.modules.tutor.answers import split_closing_question
from app.modules.users import service as users
from app.modules.users.models import Role

router = APIRouter()


@router.get("/")
def home(request: Request, db: DbSession, current: ReadyUser, ai: AI) -> Response:
    user = current.user
    if user.role == Role.ADMIN:
        return render(
            request,
            "home/admin.html",
            current,
            counts=users.count_by_role(db),
            class_count=len(academics.list_classes(db)),
            module_count=sum(materials.count_modules_by_scope(db).values()),
            teaching_count=len(academics.list_teachings(db)),
            health=ai.health(),
        )
    if user.role == Role.TEACHER:
        return render(
            request,
            "home/teacher.html",
            current,
            teachings=academics.list_teachings(db, user.id),
            waiting=inbox.list_waiting(db, user),
            material_count=len(materials.list_materials(db, user)),
            quiz_count=len(quizzes.list_quizzes(db, user)),
        )
    school_class = academics.get_student_class(db, user.id)
    scopes = academics.list_scopes(db, user)
    last = tutor.last_answered(db, user, scopes)
    return render(
        request,
        "home/student.html",
        current,
        school_class=school_class,
        scopes=scopes,
        teacher_names=academics.teacher_names_by_subject(db, school_class),
        module_counts=materials.count_modules_by_scope(db),
        last=last,
        last_scope=next((item for item in scopes if last and item.subject_id == last.subject_id), None),
        last_parts=split_closing_question(last.answer) if last else None,
        questions=inbox.list_for_student(db, user),
    )
