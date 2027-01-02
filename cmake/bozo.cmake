# Champions of Norrath on BozoEngine: the game's EE code recompiled by bozo-recomp, CoN's runtime/ on BozoEngine's port
# API, every Sony library native.
#
#   cmake -S . -B build/bozo -G Ninja -DCON_ELF=<boot ELF> [-DBOZO_ENGINE_DIR=<BozoEngine>] [-DBOZO_FFMPEG_ROOT=<dir>]
#
# Targets: con-headless (no window, BozoEngine's free host); with -DCON_WINDOW=ON con, the game in a window (norrath.exe
# on Windows: CON is a reserved file name there).
# Without CON_ELF: the tests, and con_compile_check, which compiles runtime/ and the runners against a stand-in
# con_functions.h (tools/con_functions_stub.py), so a machine without the disc still compiles every line of them.

set(BOZO_ENGINE_DIR "" CACHE PATH "BozoEngine's source tree (default: the release cmake/bozo_engine.json pins, in BozoEngine/)")
if(NOT BOZO_ENGINE_DIR OR BOZO_ENGINE_DIR STREQUAL "${CMAKE_SOURCE_DIR}/BozoEngine")
    include("${CMAKE_CURRENT_LIST_DIR}/bozo_engine_fetch.cmake")
    set(BOZO_ENGINE_DIR "${bozo_engine_tree}")
    set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${CMAKE_CURRENT_LIST_DIR}/bozo_engine.json")
endif()
set(CON_ELF "" CACHE FILEPATH "CoN's executable (boot ELF), extracted from the disc")
set(CON_IRX_DIR "" CACHE PATH "The disc's BG/0MOD folder (default: next to CON_ELF)")
set(CON_GEN_FILES 32 CACHE STRING "How many .cpp files the generated code is split into")
set(CON_GEN_OPT "-O1" CACHE STRING "Optimisation of the generated code")
option(CON_WINDOW "Build con, the game in a window (BozoEngine's bozo_app: SDL3, OpenGL 3.3)" OFF)
if(NOT BOZO_ENGINE_DIR OR NOT EXISTS "${BOZO_ENGINE_DIR}/CMakeLists.txt")
    message(FATAL_ERROR "CoN: set BOZO_ENGINE_DIR to BozoEngine's source tree")
endif()
if(CON_ELF AND NOT EXISTS "${CON_ELF}")
    message(FATAL_ERROR "CoN: CON_ELF ${CON_ELF} not found")
elseif(NOT CON_ELF)
    message(STATUS "CoN: no CON_ELF, building the engine, CoN's tests and con_compile_check (the game's own sources compiled, not linked)")
endif()
if(CON_ELF AND NOT CON_IRX_DIR)
    get_filename_component(con_disc "${CON_ELF}" DIRECTORY)
    set(CON_IRX_DIR "${con_disc}/BG/0MOD")
endif()
foreach(m LIBSD SDRDRV HELLO)
    if(CON_ELF AND NOT EXISTS "${CON_IRX_DIR}/${m}.IRX")
        message(FATAL_ERROR "CoN: ${CON_IRX_DIR}/${m}.IRX not found (set CON_IRX_DIR to the disc's BG/0MOD folder)")
    endif()
endforeach()
set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
if(NOT CMAKE_BUILD_TYPE)
    set(CMAKE_BUILD_TYPE Release)
endif()

set(BOZO_TMB_ELF "" CACHE FILEPATH "" FORCE)
set(BOZO_APP ${CON_WINDOW} CACHE BOOL "" FORCE)
add_subdirectory("${BOZO_ENGINE_DIR}" bozo)

# BozoEngine uses filesystem::relative for card entries. MinGW under Wine can fail to
# canonicalize a mapped drive even when the directory iterator has already opened the file.
if(MINGW)
    set(mc_source "${BOZO_ENGINE_DIR}/runtime/libs/mc.cpp")
    set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${mc_source}")
    file(READ "${mc_source}" mc_original)
    string(REPLACE "fs::relative(it->path(), host_, ec)" "it->path().lexically_relative(host_)"
           mc_patched "${mc_original}")
    if(NOT mc_patched STREQUAL mc_original)
        file(CONFIGURE OUTPUT "${CMAKE_CURRENT_BINARY_DIR}/con_mc.cpp" CONTENT "${mc_patched}" @ONLY)
        set_source_files_properties("${mc_source}" TARGET_DIRECTORY bozo_libs PROPERTIES HEADER_FILE_ONLY TRUE)
        target_sources(bozo_libs PRIVATE "${CMAKE_CURRENT_BINARY_DIR}/con_mc.cpp")
    endif()
endif()

find_package(Python3 REQUIRED COMPONENTS Interpreter)
enable_testing()
add_executable(con-card-tests tests/con_card_tests.cpp)
target_link_libraries(con-card-tests PRIVATE bozo_libs)
add_test(NAME con-card-tests COMMAND con-card-tests)

add_library(con_textures OBJECT runtime/con_textures.cpp)
target_include_directories(con_textures PUBLIC "${CMAKE_SOURCE_DIR}/runtime")
target_link_libraries(con_textures PUBLIC bozo_libs bozo_render)
add_library(con_water OBJECT runtime/con_water.cpp)
target_include_directories(con_water PUBLIC "${CMAKE_SOURCE_DIR}/runtime")
set_source_files_properties(runtime/con_vu0.cpp PROPERTIES COMPILE_OPTIONS "-frounding-math;-ffp-contract=off")
add_executable(con-vu0-tests tests/con_vu0_tests.cpp runtime/con_vu0.cpp)
target_link_libraries(con-vu0-tests PRIVATE bozo_port)
add_test(NAME con-vu0-tests COMMAND con-vu0-tests)
add_executable(con-water-tests tests/con_water_tests.cpp)
target_link_libraries(con-water-tests PRIVATE con_water)
add_test(NAME con-water-tests COMMAND con-water-tests)
add_executable(con-textures-tests tests/con_textures_tests.cpp)
target_link_libraries(con-textures-tests PRIVATE con_textures bozo_libs bozo_render)
add_test(NAME con-textures-tests COMMAND con-textures-tests)
add_executable(con-render-tests tests/con_render_tests.cpp runtime/con_lights.cpp)
target_include_directories(con-render-tests PRIVATE "${CMAKE_SOURCE_DIR}/runtime")
add_test(NAME con-render-tests COMMAND con-render-tests)
add_executable(con-tex-check EXCLUDE_FROM_ALL bozo/con_tex_check.cpp)
target_link_libraries(con-tex-check PRIVATE con_textures bozo_libs bozo_render)

set(gen_dir "${CMAKE_BINARY_DIR}/con_gen")
file(GLOB CON_RUNTIME_SOURCES CONFIGURE_DEPENDS "${CMAKE_SOURCE_DIR}/runtime/*.cpp")
list(REMOVE_ITEM CON_RUNTIME_SOURCES "${CMAKE_SOURCE_DIR}/runtime/con_textures.cpp" "${CMAKE_SOURCE_DIR}/runtime/con_water.cpp")
set(CON_HEADLESS_SOURCES bozo/con_headless.cpp bozo/con_drive.cpp)
set(CON_WINDOW_SOURCES bozo/con_window.cpp bozo/con_cheats_tab.cpp)

if(NOT CON_ELF)
    set(check_sources ${CON_RUNTIME_SOURCES})
    foreach(source ${CON_HEADLESS_SOURCES} ${CON_WINDOW_SOURCES})
        list(APPEND check_sources "${CMAKE_SOURCE_DIR}/${source}")
    endforeach()
    add_custom_command(
        OUTPUT ${gen_dir}/con_functions.h
        COMMAND Python3::Interpreter -I "${CMAKE_SOURCE_DIR}/tools/con_functions_stub.py" ${gen_dir}/con_functions.h ${check_sources}
        DEPENDS "${CMAKE_SOURCE_DIR}/tools/con_functions_stub.py" ${check_sources}
        COMMENT "Writing the stand-in con_functions.h")
    add_custom_target(con_functions_stub DEPENDS ${gen_dir}/con_functions.h)
    add_library(con_compile_check OBJECT ${CON_RUNTIME_SOURCES} ${CON_HEADLESS_SOURCES})
    target_include_directories(con_compile_check PRIVATE "${CMAKE_SOURCE_DIR}/runtime" ${gen_dir})
    target_link_libraries(con_compile_check PRIVATE con_textures con_water bozo_port bozo_render bozo_libs bozo_runtime_core bozo_host)
    target_compile_definitions(con_compile_check PRIVATE BOZO_RUN_DEFAULT_ELF="")
    add_dependencies(con_compile_check con_functions_stub)
    if(CON_WINDOW)
        target_sources(con_compile_check PRIVATE ${CON_WINDOW_SOURCES})
        target_link_libraries(con_compile_check PRIVATE bozo_app)
    endif()
    return()
endif()

get_filename_component(con_boot "${CON_ELF}" NAME)
set(region_args)
set(region_files)
if(con_boot MATCHES "^SLES_523[.](25|73)$")
    get_filename_component(con_disc "${CON_ELF}" DIRECTORY)
    set(psrs "${con_disc}/BG/DATA/PSRS.BIN")
    set(bindings "${CMAKE_SOURCE_DIR}/recomp/regions.txt")
    set(region_dir "${CMAKE_BINARY_DIR}/region")
    set(region_args "${con_boot}" "${bindings}")
    set(region_files "${CMAKE_SOURCE_DIR}/scripts/con_region.py" "${bindings}")
    add_custom_command(
        OUTPUT "${region_dir}/${con_boot}" "${region_dir}/con_addresses.h" "${region_dir}/con_calls.h"
        COMMAND Python3::Interpreter "${CMAKE_SOURCE_DIR}/scripts/con_region.py" "${CON_ELF}" "${psrs}" "${bindings}" "${region_dir}"
        DEPENDS "${CON_ELF}" "${psrs}" ${region_files}
        COMMENT "Preparing the local ${con_boot} image")
    set(CON_ELF "${region_dir}/${con_boot}")
    add_custom_target(con_region DEPENDS "${CON_ELF}")
    add_dependencies(con_textures con_region)
    target_compile_definitions(con_textures PUBLIC CON_EUROPE)
    target_include_directories(con_textures PUBLIC "${region_dir}")

    # BozoEngine 0.7.123 shares quick slots across every build in the user folder.
    if(CON_WINDOW)
        set(panel_source "${BOZO_ENGINE_DIR}/runtime/app/panel.cpp")
        set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${panel_source}")
        file(READ "${panel_source}" panel_original)
        string(REPLACE "\"states\"" "\"states/${con_boot}\"" panel_region "${panel_original}")
        if(panel_region STREQUAL panel_original)
            message(FATAL_ERROR "CoN: cannot isolate ${con_boot} quick slots with this engine")
        endif()
        file(CONFIGURE OUTPUT "${region_dir}/panel.cpp" CONTENT "${panel_region}" @ONLY)
        get_target_property(app_sources bozo_app SOURCES)
        list(FILTER app_sources EXCLUDE REGEX "(^|/)panel[.]cpp([.](o|obj))?$")
        set_property(TARGET bozo_app PROPERTY SOURCES "${app_sources}" "${region_dir}/panel.cpp")
        target_include_directories(bozo_app PRIVATE "${BOZO_ENGINE_DIR}/runtime/app")
    endif()
endif()

set(overrides_list "${gen_dir}/con_overrides.txt")
set(externals "${gen_dir}/con_externals.txt")

add_custom_command(
    OUTPUT ${overrides_list}
    COMMAND ${CMAKE_COMMAND} -E make_directory ${gen_dir}
    COMMAND Python3::Interpreter "${CMAKE_SOURCE_DIR}/tools/con_overrides_list.py" "${CMAKE_SOURCE_DIR}/runtime" ${overrides_list} ${region_args}
    DEPENDS "${CMAKE_SOURCE_DIR}/tools/con_overrides_list.py" ${CON_RUNTIME_SOURCES} ${region_files}
    COMMENT "Listing CoN's overrides")
add_custom_command(
    OUTPUT ${externals}
    COMMAND bozo-externals ${CON_ELF} ${externals} --overrides ${overrides_list} --stubs "${CMAKE_SOURCE_DIR}/recomp/con_stubs.txt"
    DEPENDS bozo-externals ${overrides_list} "${CMAKE_SOURCE_DIR}/recomp/con_stubs.txt" ${CON_ELF}
    COMMENT "Writing the externals list")

set(gen_files ${gen_dir}/con_functions.h ${gen_dir}/con_table.cpp)
math(EXPR last "${CON_GEN_FILES} - 1")
foreach(i RANGE ${last})
    string(LENGTH "${i}" len)
    if(len EQUAL 1)
        set(n "00${i}")
    elseif(len EQUAL 2)
        set(n "0${i}")
    else()
        set(n "${i}")
    endif()
    list(APPEND gen_files ${gen_dir}/con_${n}.cpp)
endforeach()
add_custom_command(
    OUTPUT ${gen_files}
    COMMAND bozo-recomp ${CON_ELF} ${gen_dir} --prefix con --files ${CON_GEN_FILES} --no-comments --externals ${externals}
    DEPENDS bozo-recomp ${externals} ${CON_ELF}
    COMMENT "Recompiling CoN")
add_custom_target(con_recompile DEPENDS ${gen_files})
add_library(con_generated OBJECT ${gen_files})
target_link_libraries(con_generated PUBLIC bozo_runtime_headers)
target_include_directories(con_generated PUBLIC ${gen_dir})
target_compile_options(con_generated PRIVATE ${CON_GEN_OPT} -w)

set(irx_dir "${gen_dir}/iop")
set(native_irx "${BOZO_ENGINE_DIR}/tools/native_irx")
set(irx_sources)
set(irx_images)
foreach(spec "LIBSD:libsd:0x8000:libsd" "SDRDRV:sdrdrv:0xe000:" "HELLO:hello:0x10000:")
    string(REPLACE ":" ";" spec "${spec}")
    list(GET spec 0 module)
    list(GET spec 1 stem)
    list(GET spec 2 base)
    list(GET spec 3 flag)
    add_custom_command(
        OUTPUT ${irx_dir}/${stem}.json ${irx_dir}/${stem}.bin ${irx_dir}/${stem}_iop.cpp
        COMMAND ${CMAKE_COMMAND} -E make_directory ${irx_dir}
        COMMAND Python3::Interpreter -I "${native_irx}/relocate.py" "${CON_IRX_DIR}/${module}.IRX" ${base} ${irx_dir}/${stem}
        COMMAND Python3::Interpreter -I "${native_irx}/recompile.py" ${irx_dir}/${stem}.json --out ${irx_dir}
        DEPENDS "${CON_IRX_DIR}/${module}.IRX" "${native_irx}/relocate.py" "${native_irx}/recompile.py"
        COMMENT "Compiling ${module}.IRX")
    list(APPEND irx_sources ${irx_dir}/${stem}_iop.cpp)
    if(flag)
        list(APPEND irx_images ${irx_dir}/${stem}.json:${flag})
    else()
        list(APPEND irx_images ${irx_dir}/${stem}.json)
    endif()
endforeach()
add_custom_command(
    OUTPUT ${irx_dir}/con_irx_images.cpp
    COMMAND Python3::Interpreter -I "${CMAKE_SOURCE_DIR}/tools/con_irx_images.py" "${native_irx}" ${irx_dir}/con_irx_images.cpp ${irx_images}
    DEPENDS "${CMAKE_SOURCE_DIR}/tools/con_irx_images.py" ${irx_sources}
    COMMENT "Writing CoN's IOP module images")
add_library(con_iop OBJECT ${irx_sources} ${irx_dir}/con_irx_images.cpp)
target_include_directories(con_iop PRIVATE "${CMAKE_SOURCE_DIR}/runtime")
target_link_libraries(con_iop PUBLIC bozo_runtime_headers bozo_libs)
target_compile_options(con_iop PRIVATE -w)

add_library(con_runtime OBJECT ${CON_RUNTIME_SOURCES})
target_include_directories(con_runtime PUBLIC "${CMAKE_SOURCE_DIR}/runtime" ${gen_dir})
target_link_libraries(con_runtime PUBLIC con_textures con_water bozo_port bozo_render bozo_libs bozo_runtime_core)
add_dependencies(con_runtime con_generated)

add_executable(con-headless ${CON_HEADLESS_SOURCES})
target_link_libraries(con-headless PRIVATE con_runtime con_textures con_water con_generated con_iop bozo_host)
target_compile_definitions(con-headless PRIVATE BOZO_RUN_DEFAULT_ELF="${CON_ELF}")


if(CON_WINDOW)
    if(WIN32)
        set(CON_WINDOW_TARGET norrath)
    else()
        set(CON_WINDOW_TARGET con)
    endif()
    add_executable(${CON_WINDOW_TARGET} ${CON_WINDOW_SOURCES})
    target_link_libraries(${CON_WINDOW_TARGET} PRIVATE con_runtime con_textures con_water con_generated con_iop bozo_host bozo_app)
    target_compile_definitions(${CON_WINDOW_TARGET} PRIVATE BOZO_RUN_DEFAULT_ELF="${CON_ELF}")
    if(WIN32)
        set(CON_ICON "${CMAKE_SOURCE_DIR}/docs/branding/norrath.ico")
        set(CON_MANIFEST "${CMAKE_SOURCE_DIR}/bozo/norrath.manifest")
        configure_file(bozo/norrath.rc.in "${CMAKE_BINARY_DIR}/norrath.rc" @ONLY)
        enable_language(RC)
        set_source_files_properties("${CMAKE_BINARY_DIR}/norrath.rc" PROPERTIES OBJECT_DEPENDS "${CON_ICON};${CON_MANIFEST}")
        target_sources(norrath PRIVATE "${CMAKE_BINARY_DIR}/norrath.rc")
        if(MINGW)
            target_link_options(norrath PRIVATE -static -Wl,--stack,268435456)
        endif()
        option(CON_GUI_SUBSYSTEM "norrath.exe without a console window (a player's build)" OFF)
        if(CON_GUI_SUBSYSTEM)
            set_target_properties(norrath PROPERTIES WIN32_EXECUTABLE ON)
        endif()
    endif()
endif()
