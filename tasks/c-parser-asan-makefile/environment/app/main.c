#include "parser.h"
#include <stdio.h>

int main(int argc, char **argv) {
    if (argc != 2) {
        fprintf(stderr, "Usage: %s KEY=VALUE\n", argc > 0 ? argv[0] : "kvparser");
        return 1;
    }
    kv_pair_t pair;
    if (parse_kv(argv[1], &pair) != 0) {
        fprintf(stderr, "INVALID\n");
        return 1;
    }
    printf("KEY=%s VAL=%s\n", pair.key, pair.value);
    return 0;
}
