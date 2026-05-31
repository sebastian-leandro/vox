"""Transcription helpers: normalisation + Whisper hallucination filter."""

from backend.utils import is_hallucination, normalise_text


def test_normalise_strips_accents_and_punctuation():
    assert normalise_text("¡Abrir Código!") == "abrir codigo"
    assert normalise_text("Open  Vivaldi, ¿sí?") == "open vivaldi si"


def test_hallucinations_detected():
    assert is_hallucination("¡Gracias por ver el vídeo!")   # the exact phantom seen
    assert is_hallucination("Thanks for watching")
    assert is_hallucination("")
    assert is_hallucination("   ")


def test_real_commands_not_flagged():
    assert not is_hallucination("abrir firefox")
    assert not is_hallucination("open vivaldi perfil data4sales")
