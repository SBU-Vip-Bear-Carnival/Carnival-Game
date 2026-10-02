ifeq ($(origin CXX),default)
CXX := clang++
endif
CXXFLAGS = -std=c++17 -Wall -Wextra -Wno-unused-parameter -I stubs
EN = -DT1_EN_PIN=31 -DT2_EN_PIN=33
DEPS = sim.cpp $(wildcard ../*.h) ../test_game_basics.ino $(wildcard stubs/*.h)

# macOS: if the default SDK cannot link (CLT 27 tapi error), pick the newest SDK that can.
ifeq ($(shell uname),Darwin)
ifeq ($(SDKROOT),)
ifneq ($(shell echo 'int main(){}' | $(CXX) -x c++ - -o /dev/null 2>/dev/null && echo ok),ok)
export SDKROOT := $(shell for s in $$(ls -d /Library/Developer/CommandLineTools/SDKs/MacOSX[0-9]*.sdk | sort -rV); do echo 'int main(){}' | SDKROOT=$$s $(CXX) -x c++ - -o /dev/null 2>/dev/null && { echo $$s; break; }; done)
endif
endif
endif

test: build/sim build/sim2 build/sim_noen
	./build/sim && ./build/sim2 && ./build/sim_noen

# One track, EN driven (31/33) so the EN logic is tested.
build/sim: $(DEPS)
	mkdir -p build
	$(CXX) $(CXXFLAGS) $(EN) -DTRACK_COUNT=1 -o $@ sim.cpp

build/sim2: $(DEPS)
	mkdir -p build
	$(CXX) $(CXXFLAGS) $(EN) -DTRACK_COUNT=2 -o $@ sim.cpp

# One track with the shipped default: EN not driven (-1).
build/sim_noen: $(DEPS)
	mkdir -p build
	$(CXX) $(CXXFLAGS) -DTRACK_COUNT=1 -o $@ sim.cpp

clean:
	rm -rf build

.PHONY: test clean
