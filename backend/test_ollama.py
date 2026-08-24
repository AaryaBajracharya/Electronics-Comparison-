import json
import sys

from language_processor import LanguageProcessorError, process_language


def main() -> None:
    query = " ".join(sys.argv[1:]) or "Find me a black Ryzen 7 laptop under 190k"

    try:
        result = process_language(query)
    except LanguageProcessorError as error:
        raise SystemExit(f"Ollama test failed: {error}") from error

    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
