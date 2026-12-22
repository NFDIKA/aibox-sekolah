from datetime import timedelta

import pytest
from sqlalchemy import select

from app.core.database import utcnow
from app.modules.auth.models import UserSession
from app.modules.auth.service import login_limiter
from app.modules.users.models import User
from tests.conftest import PASSWORD, Browser


def test_halaman_dalam_meminta_login(school):
    response = Browser().get("/", follow_redirects=False)
    assert response.headers["location"] == "/login"


def test_login_gagal_tidak_membedakan_penyebabnya(school):
    browser = Browser()
    messages = [
        browser.http.post("/login", data={"username": name, "password": "salah"}).text for name in ("raka", "hantu")
    ]
    assert all("Username atau password salah." in text for text in messages)


def test_login_terkunci_setelah_gagal_berulang(school):
    browser = Browser()
    for _ in range(5):
        browser.http.post("/login", data={"username": "nadia", "password": "salah"})
    response = browser.http.post("/login", data={"username": "nadia", "password": PASSWORD})
    assert "Terlalu banyak percobaan" in response.text
    login_limiter.reset("nadia|testclient")


def test_akun_nonaktif_langsung_keluar(db, school):
    browser = Browser("raka")
    db.get(User, school.user_ids["raka"]).is_active = False
    db.commit()
    assert browser.get("/", follow_redirects=False).headers["location"] == "/login"


def test_sesi_berakhir_setelah_lama_diam(db, school):
    browser = Browser("raka")
    db.scalar(select(UserSession)).last_seen_at = utcnow() - timedelta(hours=2)
    db.commit()
    assert browser.get("/", follow_redirects=False).headers["location"] == "/login"


def test_password_sementara_wajib_diganti(db, school):
    db.get(User, school.user_ids["raka"]).must_change_password = True
    db.commit()
    browser = Browser("raka")
    assert browser.get("/tutor", follow_redirects=False).headers["location"] == "/akun/password"
    form = {"current_password": PASSWORD, "new_password": "sandibaru9", "confirmation": "sandibaru9"}
    assert "Password berhasil diganti" in browser.post("/akun/password", form).text


def test_formulir_tanpa_csrf_ditolak(school):
    response = Browser("admin").http.post("/admin/akademik/mapel", data={"name": "Seni"})
    assert response.status_code == 403


@pytest.mark.parametrize(
    ("username", "url"),
    [
        ("raka", "/admin/pengguna"),
        ("raka", "/guru/modul"),
        ("raka", "/guru/soal"),
        ("raka", "/guru/pertanyaan"),
        ("dimas", "/admin/pengguna"),
        ("dimas", "/admin/akademik"),
        ("admin", "/tutor"),
    ],
)
def test_peran_lain_ditolak(school, username, url):
    assert Browser(username).get(url).status_code == 403


@pytest.mark.parametrize(
    ("username", "urls"),
    [
        ("admin", ["/", "/admin/pengguna", "/admin/pengguna/baru", "/admin/pengguna/impor", "/admin/akademik"]),
        ("dimas", ["/", "/guru/modul", "/guru/soal", "/guru/pertanyaan", "/tutor"]),
        ("raka", ["/", "/tutor", "/akun/password"]),
    ],
)
def test_semua_halaman_peran_terbuka(school, username, urls):
    browser = Browser(username)
    assert {url: browser.get(url).status_code for url in urls} == dict.fromkeys(urls, 200)
