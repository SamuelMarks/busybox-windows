BusyBox Windows Native (MSVC) Builds
====================================

[![License](https://img.shields.io/badge/license-CC0%20OR%20Apache--2.0%20OR%20MIT-blue.svg)](https://opensource.org/licenses/Apache-2.0)
[![CI](https://github.com/SamuelMarks/busybox-windows/actions/workflows/ci.yml/badge.svg)](https://github.com/SamuelMarks/busybox-windows/actions/workflows/ci.yml)
![Doc Coverage](https://img.shields.io/badge/doc%20coverage-100%25-brightgreen)
![Test Coverage](https://img.shields.io/badge/test%20coverage-100%25-brightgreen)

This repository provides **native Windows builds** of [BusyBox](https://busybox.net/)—"The Swiss Army Knife of Embedded Linux"—compiled with Microsoft Visual C++ (MSVC) and CMake.

BusyBox combines tiny versions of many common UNIX utilities into a single multi-call binary. Historically, running BusyBox on Windows required virtualization (WSL2), heavy runtime emulation environments (Cygwin/MSYS2 DLLs), or complex unmaintained forks.

This project's mission is to provide true native Windows binaries (`busybox.exe`) that compile cleanly under MSVC without requiring runtime DLL emulators.

---

## Architecture: `auto-win-msvc` + Out-of-Tree `cdd-c-transform` Lowering

All POSIX system calls, process spawning, file descriptors, terminal handling, `/proc` enumeration, and signals are backed directly by the modular **[auto-win-msvc](https://github.com/SamuelMarks/auto-win-msvc)** compatibility layer and out-of-tree **[cdd-c](https://github.com/offscale/cdd-c)** AST/CST source transformation.

By separating POSIX/Linux platform polyfills and automated C lowering from the BusyBox build harness:
- **Zero `.c`/`.h` Files and Zero Upstream Mutations:** No `.h`, `.c`, or diff files are stored in `busybox-windows`, and the upstream `busybox` repository remains 100% pristine. All POSIX/Linux/BSD/DOS polyfills live in `auto-win-msvc`, generated configuration headers are emitted into `${CMAKE_CURRENT_BINARY_DIR}/generated/include`, and GNU/C99 constructs are lowered out-of-tree into `${CMAKE_CURRENT_BINARY_DIR}/src_gen` via `cdd-c-transform --with-auto-win-msvc`.
- **Single-Source-of-Truth Applet Manifest:** `scripts/applets_manifest.py` declaratively defines all 135 enabled applets, their dispatch macros, Kconfig symbols, and required source files, driving both `scripts/generate_autoconf.py` and `scripts/generate_applet_tables.py` at build time.
- **High Performance:** Lightweight, native Windows execution with fast startup and low overhead.
- **100% Tested & Strongly Typed:** 100% Python line, branch, function, and docstring coverage (`pytest --cov --cov-branch --cov-fail-under=100`, `mypy --strict`, `interrogate --fail-under=100`) alongside functional CTest verification suites (`scripts/run_applet_test.py`) covering coreutils, archival, editors, findutils, procps, shells (`ash`, `hush`, `sh`), and loopback networking (`httpd`, `wget`, `nc`, `dnsd`, `nslookup`, `ftpget`, `ftpput`, `telnet`, `ping`).

---

## Enabled Applets (135 Total)

- **Coreutils & Text:** `[`, `[[`, `base32`, `base64`, `basename`, `cat`, `chmod`, `cksum`, `comm`, `cp`, `crc32`, `cut`, `date`, `df`, `dirname`, `dos2unix`, `du`, `echo`, `env`, `expand`, `factor`, `false`, `fold`, `head`, `id`, `ln`, `ls`, `md5sum`, `mkdir`, `mktemp`, `mv`, `nl`, `od`, `paste`, `printenv`, `printf`, `pwd`, `readlink`, `realpath`, `rm`, `rmdir`, `seq`, `sha1sum`, `sha256sum`, `sha384sum`, `sha3sum`, `sha512sum`, `shuf`, `sleep`, `sort`, `split`, `stat`, `sum`, `sync`, `tail`, `tee`, `test`, `touch`, `tr`, `true`, `truncate`, `tsort`, `uname`, `unexpand`, `uniq`, `unix2dos`, `unlink`, `usleep`, `uudecode`, `uuencode`, `wc`, `whoami`, `yes`
- **Archival & Compression:** `ar`, `bunzip2`, `bzcat`, `bzip2`, `cpio`, `gunzip`, `gzip`, `lzop`, `lzopcat`, `tar`, `unlzop`, `unxz`, `unzip`, `xz`, `xzcat`, `zcat`
- **Editors & Search:** `awk`, `cmp`, `diff`, `ed`, `egrep`, `fgrep`, `find`, `grep`, `patch`, `sed`, `vi`, `xargs`
- **Shells:** `ash`, `hush`, `sh`
- **Process & System Utilities:** `cal`, `clear`, `free`, `hexdump`, `hexedit`, `kill`, `killall`, `pgrep`, `pidof`, `pkill`, `ps`, `reset`, `strings`, `time`, `uptime`, `watch`, `which`, `xxd`, `bc`, `dc`
- **Networking:** `dnsd`, `ftpget`, `ftpput`, `httpd`, `nc`, `nslookup`, `ping`, `ping6`, `telnet`, `telnetd`, `wget`

---

## Releases

Pre-compiled packages are available on the [Releases](../../releases) tab.

### Included Packages:
- **Standalone Windows Executable (`busybox-*-X64.exe`):** Raw single-file native Windows binary ready to run directly without installation.
- **NSIS Setup Installer (`busybox-*-X64-setup.exe`):** Windows installer with option to add BusyBox to the system PATH.
- **WiX MSI Installer (`busybox-*-X64.msi`):** Windows Installer package for enterprise and automated deployments.
- **Portable Windows ZIP Archive (`busybox-*-X64.zip`):** Standalone archive containing `busybox.exe` and documentation.
- **32-bit Protected-Mode DOS Executable & Archives (`busybox-*-dos32.exe`, `busybox-*-dos32.zip`, `busybox-*-msdos-1.25.zip`, `busybox-*-msdos-2.0.zip`, `busybox-*-msdos-4.0.zip`):** OpenWatcom v2 32-bit DOS builds bundled with `DOS32A.EXE` (including legacy-patched `DOS32A.EXE` for MS-DOS 1.25 and 2.0).

---

## Building Locally

To build BusyBox for Windows from source using Visual Studio / MSVC:

1. Clone `busybox`, `auto-win-msvc`, and `busybox-windows` side-by-side:
   ```cmd
   git clone --depth 200 https://git.busybox.net/busybox
   git -C busybox checkout -B master e6302b2711d851bfb17eaf9316514c9d0a806cc7
   git clone https://github.com/SamuelMarks/auto-win-msvc.git
   git clone https://github.com/SamuelMarks/busybox-windows.git
   ```

2. Open an MSVC Developer Command Prompt and navigate to `busybox-windows`:
   ```cmd
   cd busybox-windows
   ```

3. Configure and compile using CMake:
   ```cmd
   cmake -B build -S . -DCMAKE_BUILD_TYPE=Release
   cmake --build build --config Release
   ```

4. Run functional CTest and Python test suites:
   ```cmd
   ctest --test-dir build -C Release --output-on-failure
   pytest
   ```

5. Package installers (or run `release.bat` to automate steps 1–5):
   ```cmd
   cd build
   cpack -C Release -G ZIP
   cpack -C Release -G NSIS
   ```

---

## Building for 32-bit Protected-Mode DOS (OpenWatcom v2)

In addition to native Windows builds, this repository supports compiling BusyBox for **32-bit Protected-Mode DOS** (`DOS/32A` / `DOS/4GW`) using **OpenWatcom v2** (`wcl386`):

```cmd
release_dos.bat
```

Or directly via CMake with OpenWatcom `wmake`:

```bash
cmake -G "Watcom WMake" -B build_dos -S . \
  -DCMAKE_SYSTEM_NAME=DOS \
  -DCMAKE_SYSTEM_PROCESSOR=I386 \
  -DCMAKE_C_COMPILER="$WATCOM/binl64/wcl386" \
  -DCMAKE_C_FLAGS_INIT="-bt=dos -mf -3r -zq" \
  -DCMAKE_BUILD_TYPE=Release \
  -DBUILD_SHARED_LIBS=OFF \
  -DBUILD_TESTING=OFF
cmake --build build_dos --config Release
```

### MS-DOS 1.25, 2.0, and 4.0 Vagrant Verification (`vagrant/dos/Vagrantfile`)

A multi-machine Vagrant environment (`msdos-1.25`, `msdos-2.0`, `msdos-4.0`) in [`vagrant/dos/Vagrantfile`](vagrant/dos/Vagrantfile) automatically provisions OpenWatcom v2 on the host, cross-compiles `busybox.exe` for 32-bit DOS, adapts `DOS32A.EXE` for legacy MS-DOS 1.25 and 2.0 compatibility, uploads `BUSYB32.EXE` over the `COM1` serial/telnet bridge (`SERGET.COM`), and executes the CTest functional verification suite inside live MS-DOS virtual machines:

```bash
cd vagrant/dos
vagrant up msdos-4.0 --provider=qemu
vagrant up msdos-2.0 --provider=qemu
vagrant up msdos-1.25 --provider=qemu
```

---

## Quality & Coverage Gates

All Python build, out-of-tree header codegen, and test-orchestration modules enforce 100% docstring, type, line, branch, and function coverage via `pre-commit`:

```bash
pre-commit run --all-files
```

---

## License

This build system and integration packaging are tri-licensed under:
- [CC0 1.0 Universal](LICENSE-CC0)
- [Apache License 2.0](LICENSE-APACHE)
- [MIT License](LICENSE-MIT)

BusyBox itself is licensed under the GNU General Public License version 2 (GPL-2.0).
