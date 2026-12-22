"""Contoh jawabannya diambil dari uji gemma4:e2b yang sebenarnya."""

import pytest

from app.modules.tutor.answers import interpret, split_closing_question


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Halo! Saya Lentera, tutor untuk modul IPA fotosintesis.\n\nDaun hijau.", "Daun hijau."),
        ("Halo! Saya Lentera, siap membantu kamu belajar tentang fotosintesis.\n\nOksigen.", "Oksigen."),
        ("Halo! Berdasarkan materi yang ada, stomata penting.", "Berdasarkan materi yang ada, stomata penting."),
        ("Stomata adalah lubang kecil.", "Stomata adalah lubang kecil."),
        ("Halogen adalah unsur golongan 17.", "Halogen adalah unsur golongan 17."),
        ("Halo!", "Halo!"),
    ],
)
def test_sapaan_berulang_dibuang(raw, expected):
    assert interpret(raw, "Lentera") == expected


def test_penanda_tidak_ada_di_tengah_jawaban_tetap_dianggap_tidak_ada():
    assert interpret("Materi tidak menyebut suhu ideal.\n\nTIDAK_ADA_DI_MODUL\n\nCoba lagi?", "Lentera") is None


@pytest.mark.parametrize(
    ("answer", "parts"),
    [
        ("Daun hijau.\n\nCahaya apa yang diserap?", ("Daun hijau.", "Cahaya apa yang diserap?")),
        ("Daun hijau karena klorofil.", ("Daun hijau karena klorofil.", "")),
        ("Apa yang kamu maksud?", ("Apa yang kamu maksud?", "")),
    ],
)
def test_pertanyaan_pancingan_dipisahkan(answer, parts):
    assert split_closing_question(answer) == parts
