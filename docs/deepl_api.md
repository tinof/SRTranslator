# DeepL translator

## Usage

`DeeplApi` calls the official DeepL API and needs an API key.

```
from srtranslator.translators.deepl_api import DeeplApi

translator = DeeplApi(api_key='your_api_key') # As a recommendation, put in in a .env file and load it with python-dotenv

translator.translate(text, source_language, destination_language)

translator.quit() # Totally optional
```

### From CLI:

`deepl-api` is the default and only translator, so `-t` can be left out. The key comes from
`--auth` or the `DEEPL_API_KEY` environment variable.

```
python -m srtranslator --auth YOUR_API_KEY -i src_lang -o target_lang /path/to/srt
```

or

```
export DEEPL_API_KEY=YOUR_API_KEY
python -m srtranslator --translator deepl-api -i src_lang -o target_lang /path/to/srt
```

## Supported languages

Refer to the DeepL API documentation.

## Limitations

One request carries at most 5000 characters (`max_char`) and 50 cues (`max_items`).
