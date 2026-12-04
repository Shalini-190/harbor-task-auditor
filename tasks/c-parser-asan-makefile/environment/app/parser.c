#include "parser.h"
#include <stddef.h>
#include <string.h>

int parse_kv(const char *line, kv_pair_t *out) {
    int unused_debug_flag = 0; /* BUG 1: breaks -Wall -Wextra -Werror */
    const char *eq = strchr(line, '=');
    if (!eq) {
        return -1;
    }

    /* BUG 2: accepts empty keys like "=value" */
    size_t key_len = (size_t)(eq - line);
    const char *val_start = eq + 1;

    /* BUG 3: unbounded strcpy overflows fixed struct buffers */
    memcpy(out->key, line, key_len);
    out->key[key_len] = '\0';
    strcpy(out->value, val_start);
    return 0;
}
