"""Kesalahan yang dikenal aplikasi. Pesannya aman ditampilkan ke pengguna."""


class AppError(Exception):
    """Aturan bisnis dilanggar, misalnya username sudah dipakai."""

    status_code = 400

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class NotFoundError(AppError):
    """Data tidak ada, atau tidak boleh dilihat pengguna ini."""

    status_code = 404


class ForbiddenError(AppError):
    status_code = 403


class AIUnavailableError(AppError):
    """Layanan AI mati, lambat, atau modelnya belum terpasang."""

    status_code = 503


class LoginRequiredError(Exception):
    """Pengguna harus masuk terlebih dahulu."""


class PasswordChangeRequiredError(Exception):
    """Pengguna masih memakai password sementara."""
