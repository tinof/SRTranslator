import glob
import os

from srtranslator import SrtFile
from srtranslator.translators.deepl_api import DeeplApi

folder = "srt_test/"
# One client serves every file; the key comes from the environment.
translator = DeeplApi(api_key=os.environ["DEEPL_API_KEY"])

for filepath in glob.glob(os.path.join(folder, "**/*.srt"), recursive=True):
    srt = SrtFile(filepath)
    srt.translate(translator, "en", "es")
    srt.wrap_lines()
    srt.save(f"{os.path.splitext(filepath)[0]}_translated.srt")

translator.quit()
