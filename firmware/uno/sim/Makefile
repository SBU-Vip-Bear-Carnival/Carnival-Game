# Host sim of the three Uno sketches: make -C firmware/uno/sim
ifeq ($(origin CXX),default)
CXX := clang++
endif
CXXFLAGS = -std=c++17 -O1 -Wall -Wextra -Wno-unused-parameter -I stubs
DEPS = sim.cpp $(wildcard stubs/*.h ../brain/* ../track/* ../lights/*)

# macOS: if the default SDK cannot link (CLT 27 tapi error), pick the newest SDK that can (as firmware/carnival/sim).
ifeq ($(shell uname),Darwin)
ifeq ($(SDKROOT),)
ifneq ($(shell echo 'int main(){}' | $(CXX) -x c++ - -o /dev/null 2>/dev/null && echo ok),ok)
export SDKROOT := $(shell for s in $$(ls -d /Library/Developer/CommandLineTools/SDKs/MacOSX[0-9]*.sdk | sort -rV); do echo 'int main(){}' | SDKROOT=$$s $(CXX) -x c++ - -o /dev/null 2>/dev/null && { echo $$s; break; }; done)
endif
endif
endif

test: build/sim build/sim1
	./build/sim && ./build/sim1

build/sim: $(DEPS)
	mkdir -p build
	$(CXX) $(CXXFLAGS) -DT2_ON=1 -o $@ sim.cpp

# Track 2 off (the shipped default): one track, Solo
build/sim1: $(DEPS)
	mkdir -p build
	$(CXX) $(CXXFLAGS) -DT2_ON=0 -o $@ sim.cpp

clean:
	rm -rf build

.PHONY: test clean
