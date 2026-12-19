import os
import sys
import time

from src.search_engine import SearchEngine


def _read_character():
    if os.name == "nt":
        import msvcrt
        return msvcrt.getwch()
    return sys.stdin.read(1)


def _read_query(engine, prompt):
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        return input(prompt)

    if os.name != "nt":
        import termios
        import tty

        terminal_fd = sys.stdin.fileno()
        previous_settings = termios.tcgetattr(terminal_fd)
        tty.setraw(terminal_fd)
    else:
        previous_settings = None

    value = ""
    sys.stdout.write(prompt)
    sys.stdout.flush()

    def redraw():
        suggestions = engine.live_suggestions(value)
        hints = []
        if suggestions["completions"]:
            hints.append("Complete: " + ", ".join(suggestions["completions"]))
            hints.append("Tab: accept first")
        if suggestions["correction"]:
            hints.append("Did you mean: {}?".format(suggestions["correction"]))
        sys.stdout.write("\r\033[2K" + prompt + value)
        sys.stdout.write("\r\n\033[2K" + " | ".join(hints))
        sys.stdout.write("\033[1A")
        sys.stdout.flush()

    try:
        while True:
            character = _read_character()
            if character in ("\r", "\n"):
                break
            if character in ("\x00", "\xe0"):
                _read_character()
                continue
            if character in ("\x08", "\x7f"):
                value = value[:-1]
                redraw()
                continue
            if character == "\t":
                suggestions = engine.live_suggestions(value)
                if suggestions["completions"]:
                    parts = value.rsplit(None, 1)
                    preceding = parts[0] + " " if len(parts) == 2 else ""
                    value = preceding + suggestions["completions"][0]
                    redraw()
                continue
            if character == "\x03":
                raise KeyboardInterrupt
            if character.isprintable():
                value += character
                redraw()
    finally:
        if previous_settings is not None:
            termios.tcsetattr(terminal_fd, termios.TCSADRAIN, previous_settings)
        sys.stdout.write(
            "\r\033[2K" + prompt + value + "\r\n\033[2K\r\n"
        )
        sys.stdout.flush()
    return value.strip()


class Console:
    CYAN = "\033[96m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    RED = "\033[91m"
    BOLD = "\033[1m"
    RESET = "\033[0m"

    @classmethod
    def show(cls, message, color=""):
        print(color + message + cls.RESET)


def main():
    data_directory = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
    started = time.perf_counter()
    engine = SearchEngine(data_directory)
    elapsed_ms = (time.perf_counter() - started) * 1000
    Console.show(
        "Indexed {} documents and {} unique terms in {:.2f} ms.".format(
            len(engine.documents), engine.trie.word_count, elapsed_ms
        ),
        Console.GREEN,
    )

    while True:
        print("\n" + Console.BOLD + "VELOCE SEARCH ENGINE" + Console.RESET)
        print("1. Search")
        print("2. Autocomplete")
        print("3. Exit")
        choice = input("Choose an option: ").strip()

        if choice == "1":
            query = _read_query(engine, "Search query: ")
            started = time.perf_counter()
            response = engine.search(query)
            elapsed_ms = (time.perf_counter() - started) * 1000
            print("\nSearch completed in {:.2f} ms".format(elapsed_ms))
            for misspelled, correction in response["corrections"]:
                Console.show(
                    "Did you mean: {}? (for '{}')".format(correction, misspelled),
                    Console.YELLOW,
                )
            if not response["results"]:
                Console.show("No matching documents found.", Console.RED)
            for rank, result in enumerate(response["results"], start=1):
                Console.show(
                    "{}. {}  |  TF-IDF: {:.6f}".format(
                        rank, result["name"], result["score"]
                    ),
                    Console.CYAN,
                )
                print("   " + result["snippet"])
        elif choice == "2":
            prefix = _read_query(engine, "Enter a prefix: ")
            started = time.perf_counter()
            suggestions = engine.autocomplete(prefix)
            elapsed_ms = (time.perf_counter() - started) * 1000
            Console.show(
                "Autocomplete ({:.2f} ms): {}".format(
                    elapsed_ms, ", ".join(suggestions) if suggestions else "No matches"
                ),
                Console.GREEN,
            )
        elif choice == "3":
            print("Goodbye!")
            return
        else:
            Console.show("Please choose 1, 2, or 3.", Console.RED)


if __name__ == "__main__":
    main()
