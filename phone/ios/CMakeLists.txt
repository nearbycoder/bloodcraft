# The Xcode project. tools/phone/ios builds SDL and the game's library first, then makes this with CMake.
cmake_minimum_required(VERSION 3.24)
project(Bloodcraft C OBJC)
find_package(SDL3 REQUIRED CONFIG COMPONENTS SDL3-static)
file(GLOB_RECURSE CARRIED RELATIVE ${CARRIED_DIR} ${CARRIED_DIR}/*)
set(BESIDE ${CMAKE_CURRENT_SOURCE_DIR}/Assets.xcassets ${CMAKE_CURRENT_SOURCE_DIR}/PrivacyInfo.xcprivacy)
set_source_files_properties(${BESIDE} PROPERTIES MACOSX_PACKAGE_LOCATION Resources)
add_executable(Bloodcraft MACOSX_BUNDLE main.m ${BESIDE})
target_compile_options(Bloodcraft PRIVATE -fobjc-arc)
target_link_libraries(Bloodcraft PRIVATE ${GAME_LIB} SDL3::SDL3-static "-framework OpenGLES" "-framework UIKit")
# The first thread of an iOS app has one megabyte of stack; the game wants what a computer gives it.
target_link_options(Bloodcraft PRIVATE "-Wl,-stack_size,0x1000000")
set_target_properties(Bloodcraft PROPERTIES MACOSX_BUNDLE_INFO_PLIST ${CMAKE_CURRENT_SOURCE_DIR}/Info.plist
  XCODE_ATTRIBUTE_PRODUCT_BUNDLE_IDENTIFIER app.bloodcraft.game XCODE_ATTRIBUTE_TARGETED_DEVICE_FAMILY "1,2"
  XCODE_ATTRIBUTE_ASSETCATALOG_COMPILER_APPICON_NAME AppIcon
  XCODE_ATTRIBUTE_MARKETING_VERSION "${GAME_VERSION}" XCODE_ATTRIBUTE_CURRENT_PROJECT_VERSION "${GAME_BUILD}"
  XCODE_ATTRIBUTE_CODE_SIGNING_ALLOWED "${SIGN}" XCODE_ATTRIBUTE_DEVELOPMENT_TEAM "${TEAM}")
add_custom_command(TARGET Bloodcraft POST_BUILD COMMAND ${CMAKE_COMMAND} -E copy_directory ${CARRIED_DIR} $<TARGET_BUNDLE_DIR:Bloodcraft>)
