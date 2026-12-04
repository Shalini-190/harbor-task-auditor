#ifndef PARSER_H
#define PARSER_H

#define MAX_KEY_LEN 64
#define MAX_VAL_LEN 128

typedef struct {
    char key[MAX_KEY_LEN];
    char value[MAX_VAL_LEN];
} kv_pair_t;

int parse_kv(const char *line, kv_pair_t *out);

#endif
