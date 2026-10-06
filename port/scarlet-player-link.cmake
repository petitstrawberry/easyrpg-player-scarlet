# SPDX-License-Identifier: MIT
# Apply native loader options only to Player, after its target is defined.
# Configure symbol probes and dependency builds keep their strict static link.
function(scarlet_player_native_loader)
  if(NOT TARGET "${EXE_NAME}")
    message(FATAL_ERROR "Player executable target was not configured")
  endif()
  # LLD retains strong dl* imports with dynamic-undefined-weak even without
  # a shared-library input. package-player.py permits only native loader APIs.
  target_link_options("${EXE_NAME}" PRIVATE
    "-Wl,-pie,-z,dynamic-undefined-weak,--dynamic-linker=/bin/scarlet-ld,--unresolved-symbols=ignore-all")
endfunction()
cmake_language(DEFER CALL scarlet_player_native_loader)
