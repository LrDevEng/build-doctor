cmake_minimum_required(VERSION 3.25)
project(sensorlib LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

option(SENSORLIB_SANITIZE "Build with AddressSanitizer and UBSan" OFF)

add_library(sensorlib
  cpp/src/moving_average.cpp
)
target_include_directories(sensorlib PUBLIC cpp/include)
target_compile_options(sensorlib PUBLIC -Wall -Wextra)

if(SENSORLIB_SANITIZE)
  target_compile_options(sensorlib PUBLIC -fsanitize=address,undefined -fno-omit-frame-pointer)
  target_link_options(sensorlib PUBLIC -fsanitize=address,undefined)
endif()

enable_testing()
find_package(GTest REQUIRED)
include(GoogleTest)

add_executable(sensorlib_tests
  cpp/tests/test_moving_average.cpp
  cpp/tests/test_ring_buffer.cpp
)
target_link_libraries(sensorlib_tests PRIVATE sensorlib GTest::gtest_main)
gtest_discover_tests(sensorlib_tests DISCOVERY_MODE PRE_TEST)
