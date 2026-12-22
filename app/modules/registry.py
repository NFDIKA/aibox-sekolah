"""Mendaftarkan semua model agar SQLAlchemy mengenal setiap tabel.

Modul baru yang punya tabel cukup ditambahkan di sini.
"""

from app.modules.academics import models as academics_models
from app.modules.auth import models as auth_models
from app.modules.inbox import models as inbox_models
from app.modules.materials import models as materials_models
from app.modules.quizzes import models as quizzes_models
from app.modules.tutor import models as tutor_models
from app.modules.users import models as users_models

__all__ = [
    "academics_models",
    "auth_models",
    "inbox_models",
    "materials_models",
    "quizzes_models",
    "tutor_models",
    "users_models",
]
