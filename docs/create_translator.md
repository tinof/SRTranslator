# Create your own translator

Subclass `Translator` and implement `translate_single`.

you can put more methods here, even a constructor, but `translate_single` is mandatory. The base
class's `translate` calls it, and its default `translate_batch` joins a list of lines with
newlines, translates them in one call and splits the result again.

```
from srtranslator.translators.base import Translator

class CustomTranslator(Translator):
    # This is a limitation cause not all translators can translate more than a few characters
    max_char: int = 5000

    def translate_single(
        self,
        text: str,
        source_language: str,
        destination_language: str,
        context: str | None = None,
    ) -> str:
        return "Do your magic here. Call an API, piglatin it, whatever, do WTF you want"
```

And use it the same way as the built-in translator (`examples/custom_translator.py`).
