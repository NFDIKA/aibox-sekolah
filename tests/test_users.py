import re
from io import BytesIO

from openpyxl import Workbook, load_workbook
from sqlalchemy import select

from app.modules.academics import service as academics
from app.modules.academics.models import Enrollment
from app.modules.users.models import User
from tests.conftest import Browser


def make_xlsx(rows: list[list]) -> bytes:
    workbook = Workbook()
    for row in rows:
        workbook.active.append(row)
    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def upload(browser: Browser, content: bytes):
    return browser.post("/admin/pengguna/impor", files={"file": ("data.xlsx", content)})


def test_tambah_siswa_menampilkan_password_sekali(db, school):
    form = {"full_name": "Bima", "username": "0081230000", "role": "siswa", "class_id": school.class_ids["8A"]}
    page = Browser("admin").post("/admin/pengguna/baru", form).text
    assert "Password sementara" in page
    user = db.scalar(select(User).where(User.username == "0081230000"))
    assert user.must_change_password
    assert academics.get_student_class(db, user.id).name == "8A"


def test_username_ganda_dan_siswa_tanpa_kelas_ditolak(school):
    browser = Browser("admin")
    duplicate = {"full_name": "X", "username": "raka", "role": "guru"}
    assert "sudah dipakai" in browser.post("/admin/pengguna/baru", duplicate).text
    no_class = {"full_name": "X", "username": "baru", "role": "siswa"}
    assert "Kelas wajib dipilih" in browser.post("/admin/pengguna/baru", no_class).text


def test_pindah_kelas_menyimpan_riwayat(db, school):
    user_id = school.user_ids["raka"]
    form = {"full_name": "Raka", "username": "raka", "class_id": school.class_ids["8A"], "is_active": "true"}
    Browser("admin").post(f"/admin/pengguna/{user_id}", form)
    history = db.scalars(select(Enrollment).where(Enrollment.student_id == user_id)).all()
    assert sorted(item.is_active for item in history) == [False, True]
    assert academics.get_student_class(db, user_id).name == "8A"


def test_admin_tidak_bisa_menonaktifkan_atau_menghapus_diri(db, school):
    browser, admin_id = Browser("admin"), school.user_ids["admin"]
    browser.post(f"/admin/pengguna/{admin_id}", {"full_name": "Admin", "username": "admin"})
    browser.post(f"/admin/pengguna/{admin_id}/hapus")
    assert db.get(User, admin_id).is_active


def test_akun_tanpa_riwayat_terhapus_dan_yang_punya_riwayat_tidak(db, school):
    browser = Browser("admin")
    browser.post(f"/admin/pengguna/{school.user_ids['nadia']}/hapus")
    page = browser.post(f"/admin/pengguna/{school.user_ids['dimas']}/hapus").text
    assert "Nonaktifkan saja" in page
    assert db.get(User, school.user_ids["nadia"]) is None
    assert db.get(User, school.user_ids["dimas"]) is not None


def test_reset_password_menutup_sesi_lama(school):
    student = Browser("raka")
    Browser("admin").post(f"/admin/pengguna/{school.user_ids['raka']}/reset-password")
    assert student.get("/", follow_redirects=False).headers["location"] == "/login"


def test_impor_memeriksa_setiap_baris(db, school):
    rows = [
        ["Nama", "Username", "Peran", "Kelas"],
        ["Siti", 81234567, "Siswa", "8a"],
        ["Guru Baru", "guru.baru", "guru", None],
        ["=1+1", "rumus", "guru", None],
        ["Ganda", "guru.baru", "guru", None],
        ["Lama", "raka", "siswa", "8B"],
        ["Kelas Salah", "0081111111", "siswa", "8D"],
        [None, "0082222222", "siswa", "8B"],
        ["Penyusup", "bos", "admin", None],
    ]
    # Sel rumus dibaca kosong karena Excel belum menghitungnya, jadi ikut ditandai.
    browser = Browser("admin")
    page = upload(browser, make_xlsx(rows)).text
    assert "2 siap diimpor" in page and "6 bermasalah" in page
    for message in ("ganda di file", "sudah dipakai di sistem", "8D", "Nama wajib diisi", "Peran harus"):
        assert message in page

    key = re.search(r'name="key" value="([^"]+)"', page).group(1)
    response = browser.post("/admin/pengguna/impor/konfirmasi", {"key": key})
    sheet = load_workbook(BytesIO(response.content)).active
    assert [row[1].value for row in sheet.iter_rows(min_row=2)] == ["0081234567", "guru.baru"]
    assert db.scalar(select(User).where(User.username == "0081234567")).full_name == "Siti"
    assert browser.post("/admin/pengguna/impor/konfirmasi", {"key": key}).status_code == 404


def test_impor_menolak_file_rusak_dan_kolom_salah(school):
    browser = Browser("admin")
    assert "tidak bisa dibaca" in upload(browser, b"bukan excel").text
    assert "Judul kolom harus" in upload(browser, make_xlsx([["A", "B"], ["x", "y"]])).text


def test_template_impor_bisa_langsung_dipakai(school):
    browser = Browser("admin")
    template = browser.get("/admin/pengguna/impor/template").content
    assert "2 siap diimpor" in upload(browser, template).text
