CC ?= gcc
CFLAGS ?= -Wall -Wextra -Werror -O2
TARGET = kvparser

all: $(TARGET)

$(TARGET): main.c parser.c parser.h
	$(CC) $(CFLAGS) -o $(TARGET) main.c parser.c

clean:
	rm -f $(TARGET) $(TARGET).exe

.PHONY: all clean
