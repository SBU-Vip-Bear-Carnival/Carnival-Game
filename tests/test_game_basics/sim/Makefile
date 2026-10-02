CXX ?= clang++
CXXFLAGS = -std=c++17 -Wall -Wextra -Wno-unused-parameter -I stubs -DT1_EN_PIN=31 -DT2_EN_PIN=33
DEPS = sim.cpp $(wildcard ../*.h) ../test_game_basics.ino $(wildcard stubs/*.h)

test: build/sim build/sim2
	./build/sim && ./build/sim2

build/sim: $(DEPS)
	mkdir -p build
	$(CXX) $(CXXFLAGS) -DTRACK_COUNT=1 -o $@ sim.cpp

build/sim2: $(DEPS)
	mkdir -p build
	$(CXX) $(CXXFLAGS) -DTRACK_COUNT=2 -o $@ sim.cpp

clean:
	rm -rf build

.PHONY: test clean
