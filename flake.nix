{
  description = "EasyRPG Player for Scarlet";

  nixConfig = {
    extra-substituters = [ "https://scarlet-rust-toolchain.cachix.org" ];
    extra-trusted-public-keys = [
      "scarlet-rust-toolchain.cachix.org-1:p+coBExi0nNTIvWF/oM9H9/1/GhwFtqGZ2Vs+4pYl6o="
    ];
  };

  inputs = {
    # The Scarlet toolchain and its offline Cargo sources.
    scarlet-rust-nix.url = "github:petitstrawberry/scarlet-rust-nix/4fc8f51c28700bcdf99d3e6a9df8efe7345ccef7";
    # The toolchain's own package set, so its cached builds are reused.
    nixpkgs.follows = "scarlet-rust-nix/nixpkgs";
  };

  outputs =
    { nixpkgs, scarlet-rust-nix, ... }:
    let
      lib = nixpkgs.lib;
      systems = [
        "aarch64-darwin"
        "aarch64-linux"
        "x86_64-linux"
      ];
      manifest = lib.importJSON ./sources.lock.json;
      # Every pinned Git source is on GitHub; fetch each as a tarball.
      github =
        url: rev:
        let
          parts = builtins.match "https://github.com/([^/]+)/([^/]+)" url;
        in
        builtins.fetchTree {
          type = "github";
          owner = builtins.elemAt parts 0;
          repo = lib.removeSuffix ".git" (builtins.elemAt parts 1);
          inherit rev;
        };
    in
    {
      # Scarlet artifacts, for Scarlet images to compose:
      #
      #   scarlet-aarch64  what bundle.toml stages: bin/easyrpg-player
      packages = lib.genAttrs systems (
        system:
        let
          pkgs = nixpkgs.legacyPackages.${system};
          llvm = pkgs.llvmPackages_21;
          toolchain = scarlet-rust-nix.packages.${system}.scarlet-rust-toolchain;
          src = lib.fileset.toSource {
            root = ./.;
            fileset = lib.fileset.unions [
              ./env.sh
              ./sources.lock.json
              ./port
            ];
          };
          gitSources = map (entry: {
            inherit (entry) path;
            tree = github entry.url entry.commit;
          }) manifest.git;
          archives = map (entry: {
            inherit (entry) path;
            archive = pkgs.fetchurl { inherit (entry) url sha256; };
          }) manifest.archives;
          llvmSource = github manifest.external.LLVM.url manifest.external.LLVM.commit;
          source = path: (lib.findFirst (entry: entry.path == path) null gitSources).tree;
          # One offline source set for the locked Cargo builds: scarlet-libc
          # and the ScarletUI/SAS bridge. sws-client-c has no lock; it
          # depends only on Scarlet's own path crates.
          lockFile = pkgs.runCommand "easyrpg-player-cargo-lock" { nativeBuildInputs = [ pkgs.python3 ]; } ''
            python3 ${./nix/merge-locks.py} $out \
              ${source "ScarletSDK"}/scarlet-libc/Cargo.lock \
              ${src}/port/scarlet-ui/Cargo.lock
          '';
          vendor = scarlet-rust-nix.lib.vendorCargoDeps {
            inherit pkgs lockFile;
            name = "easyrpg-player-aarch64";
            hash = "sha256-uGmDGeydMmtg3Tf0W9d/C+Bwiqaa8z7n5l6s2ZAQh/s=";
          };
        in
        {
          scarlet-aarch64 = pkgs.stdenv.mkDerivation {
            name = "easyrpg-player-scarlet-aarch64";
            dontUnpack = true;
            dontConfigure = true;
            dontFixup = true;
            nativeBuildInputs = [
              pkgs.python3
              pkgs.cmake
              pkgs.ninja
              pkgs.meson
              pkgs.gnumake
              llvm.bintools-unwrapped
              toolchain
            ];
            SCARLET_RUST_TOOLCHAIN = toolchain;
            SCARLET_PROBE_CC = "${llvm.clang-unwrapped}/bin/clang";
            EASYRPG_LLVM_SOURCE = llvmSource;
            # port/scarlet-aarch64.cmake finds packages under its sysroot by
            # re-rooting the system prefix "/", which Nixpkgs' CMake drops.
            CMAKE_PREFIX_PATH = "/";
            # Every Cargo source is vendored.
            CARGO_NET_OFFLINE = "true";
            # port/build-player.sh, from a workspace laid out as
            # fetch-sources.py leaves it.
            buildPhase = ''
              runHook preBuild
              cp -R ${src} root
              chmod -R u+w root
              cd root
              ${lib.concatMapStringsSep "\n" (entry: ''
                mkdir -p "$(dirname ${entry.path})"
                cp -R ${entry.tree} ${entry.path}
                chmod -R u+w ${entry.path}
              '') gitSources}
              ${lib.concatMapStringsSep "\n" (entry: ''
                mkdir -p extract
                tar -xf ${entry.archive} -C extract
                mv extract/* ${entry.path}
                rmdir extract
              '') archives}
              mkdir -p cargo-home
              cp ${vendor}/.cargo/config.toml cargo-home/config.toml
              bash port/build-player.sh
              runHook postBuild
            '';
            installPhase = ''
              runHook preInstall
              install -Dm755 dist/easyrpg-player $out/bin/easyrpg-player
              runHook postInstall
            '';
          };
        }
      );
    };
}
