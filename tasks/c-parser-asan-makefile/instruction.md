# Fix C Key-Value Parser Bounds Errors and Strict `-Werror` Build

The C CLI utility in `parser.c` / `main.c` parses `"key=value"` strings into fixed-size buffers (`MAX_KEY_LEN = 64`, `MAX_VAL_LEN = 128`).

Currently, the codebase has three defects:
1. **Strict Compiler Failure:** `parser.c` fails to compile under the existing `Makefile` flags (`-Wall -Wextra -Werror -O2`). Fix the C source rather than weakening `Makefile` flags.
2. **Buffer Overflow / Silent Truncation:** `parse_kv` copies keys and values with `strcpy` without enforcing `MAX_KEY_LEN` (`63` max key characters + null terminator) or `MAX_VAL_LEN` (`127` max value characters + null terminator). Return `-1` cleanly if either token exceeds its buffer capacity.
3. **Malformed Input Acceptance:** Empty keys (e.g. `=value`), missing `=` delimiters, or `NULL` pointers are not consistently rejected with `-1`.

Rebuild `kvparser` cleanly with `Makefile` strict warnings intact so invalid inputs return non-zero exit status `1` without crashing.
