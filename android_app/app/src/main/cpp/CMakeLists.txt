cmake_minimum_required(VERSION 3.22.1)
project("whisper-jni")

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

# Enable 16 KB page alignment for all shared libraries to support Android 15+ 16 KB page size devices
set(CMAKE_SHARED_LINKER_FLAGS "${CMAKE_SHARED_LINKER_FLAGS} -Wl,-z,max-page-size=16384" CACHE STRING "16KB Page Alignment" FORCE)


# Configure FetchContent to fetch whisper.cpp from source
include(FetchContent)
FetchContent_Declare(
    whisper
    GIT_REPOSITORY https://github.com/ggerganov/whisper.cpp.git
    GIT_TAG        v1.6.2
)
FetchContent_MakeAvailable(whisper)

# Define our JNI shared library
add_library(whisper-jni SHARED
    whisper-jni.cpp
)

# Include directories from fetched whisper.cpp
target_include_directories(whisper-jni PRIVATE
    ${whisper_SOURCE_DIR}
)

# Link log library (for android logging if needed) and the core whisper library
find_library(log-lib log)
target_link_libraries(whisper-jni
    whisper
    ${log-lib}
)
