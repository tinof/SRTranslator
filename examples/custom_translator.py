import glob
import os

from srtranslator import SrtFile
from srtranslator.translators.base import Translator


class ShoutingTranslator(Translator):
    """A stand-in service: replace translate_single with a call to your API."""

    max_char = 5000

    def translate_single(
        self,
        text: str,
        source_language: str,
        destination_language: str,
        context: str | None = None,
    ) -> str:
        return text.upper()


folder = "srt_test/"
translator = ShoutingTranslator()

for filepath in glob.glob(os.path.join(folder, "**/*.srt"), recursive=True):
    srt = SrtFile(filepath)
    srt.translate(translator, "en", "es")
    srt.wrap_lines()
    srt.save(f"{os.path.splitext(filepath)[0]}_translated.srt")

translator.quit()
