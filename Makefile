CXX      ?= clang++
CXXFLAGS ?= -O3 -std=c++20 -Wall -Wextra -DNDEBUG

all: build/quotes

build/quotes: src/quotes.cpp $(wildcard engine/src/*.hpp)
	@mkdir -p build
	$(CXX) $(CXXFLAGS) -Iengine/src -o $@ $<

.PHONY: all
