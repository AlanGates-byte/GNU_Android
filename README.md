#  GNU/Android

Dual libc, one kernel.

GNU/Android is a lightweight hybrid userspace framework for rooted AArch64 Android devices. It brings GNU/Linux applications into the native Android environment by allowing glibc and Bionic to coexist within a private mount namespace.
Instead of replacing Android's userspace or running a separate Linux distribution, GNU/Android extends it with a writable GNU userspace at standard filesystem paths.

## Features

Native AArch64 execution with glibc and Bionic side by side.

On-demand sessions with private mount namespaces.
Writable /usr, /etc and /var backed by the module directory.

Native Android commands and existing Android mounts remain accessible.

Compatible Arch Linux ARM packages and GNU development tools.

Near-native performance without CPU emulation or continuous syscall interception.

No Termux dependency during normal operation; Termux is recommended for bootstrapping the Framework Edition.

Minimal package fetching and installation tools without libalpm.

## How it works

GNU/Android uses unshare, OverlayFS, bind mounts and pivot_root to build a hybrid root filesystem on demand. Unlike a conventional chroot with a separate distribution rootfs, it retains the Android environment while adding GNU libraries and applications.
                 
                  GNU/Android session
          +----------------+----------------+
          | Android        | GNU userspace  |
          | Bionic         | glibc          |
          | /system/bin    | /usr/bin       |
          +----------------+----------------+
          | Private mount namespace         |
          | OverlayFS + bind mounts         |
          +---------------------------------+
          |         Android Linux kernel    |
          +---------------------------------+

The session exposes /lib as a link to /usr/lib, allowing compatible GNU ELF binaries to find their expected dynamic linker. /bin continues to point to /system/bin, while /var points to /usr/var.
The default command search order prioritizes Android's /system/bin over GNU's /usr/bin. Use absolute paths such as /usr/bin/ls when a specific GNU implementation is required.

## Performance

Most framework-specific work takes place during session initialization. Once initialized, GNU binaries execute directly on the device's CPU and Linux kernel, without an instruction emulator or a userspace syscall translation layer.

Small filesystem overheads may still arise from OverlayFS and mount lookups. No formal performance benchmark is claimed.

## Editions

                      |    Full Edition                                  |     Framework Edition

    GNU userspace     |   Prebuilt                                       |    User-provided
    glibc runtime.    |  Included                                        |    Install manually
    Initial bootstrap |   Not required                                   |    Required
    Intended users    |  Users seeking a ready-to-use environment        |    Experienced users building their own environment


Download the appropriate module ZIP from GitHub Releases.

## Requirements

AArch64 Android device with authorized root access.
Compatible KernelSU-based (including FinaSU) or Magisk environment with BusyBox.

Kernel support for mount namespaces, tmpfs, OverlayFS, bind mounts and pivot_root.

Sufficient storage and compatible userspace packages.

Tested on: Google Pixel 8 Pro, Android 17. Other devices, Android versions and root configurations are not guaranteed to work.

## Installation and usage

Download the desired edition from Releases and install it through a compatible root manager.

Reboot to activate the installed module if required by the manager.

For Framework Edition, bootstrap the GNU userspace before launching a session.

Open an authorized root shell and run:
       
       unset ENV BASH_ENV
       /data/adb/modules/gnu_android/gnu-shell

Check the environment and glibc runtime:

       /data/adb/modules/gnu_android/gnu-shell --check

Run a single GNU command without opening an interactive shell:

      /data/adb/modules/gnu_android/gnu-shell -- /usr/bin/bash --version

Inside a session, Android commands and installed GNU commands are both available:
          
      /system/bin/ls /
      /usr/bin/ls /

Use exit to leave the interactive session. Changes to the module-backed directories persist across sessions.

Framework Edition: bootstrap

The Framework Edition deliberately ships without a prebuilt GNU runtime. Install the module first, then prepare compatible Arch Linux ARM packages, including glibc, its AArch64 dynamic linker, and any GNU tools and dependencies you need.

Use Termux to provide Python, curl, GNU tar, coreutils, sed and the required decompressors (xz, zstd). The bootstrap installer expects the standard Termux installation path (/data/data/com.termux/files/usr/bin).

Download the required packages with    tools/pacfetch.py into /data/local/tmp, review and independently verify them, then run the bootstrap installer from a root shell outside GNU/Android:
       
       /system/bin/sh /data/adb/modules/gnu_android/tools/install-bootstraping.sh

The bootstrap installer accepts .pkg.tar.xz and .pkg.tar.zst archives. After installing the necessary runtime, use gnu-shell --check to verify it. Consult the package documentation below for fetching options and limitations.

## Package management

One tool to fetch. One tool to install.
The utilities in tools/ (framerwork edition) or package-tools/ (full edition ) intentionally separate dependency resolution from installation:

## Tool

    
    pacfetch.py

Resolve dependencies, fetch packages, reuse cached downloads and check SHA-256 hashes.

    install.sh

Extract XZ and ZST package archives and merge their payloads into the module.
    
    install-bootstraping.sh

Install initial packages using Termux utilities.
Example for an existing GNU/Android environment with Python and the required GNU utilities   installed:
     
    cd /data/local/tmp
    python3 /data/adb/modules/gnu_android/tools/pacfetch.py git

Review the archives, verify their authenticity and ensure the staging directory is clean before running:
     
     /system/bin/sh /data/adb/modules/gnu_android/tools/install.sh
The installer processes matching archives in the current directory. Its default cleanup is intended for /data/local/tmp. It merges only usr/, etc/ and var/ payloads and uses overwrite-based installation. Successful installation is recorded in installed.txt; failed installations may be retried with the retained archives after checking the staging directory.

See the detailed documentation:

Pacfetch documentation

Package installer documentation

## Limitations and safety

This is not a complete Arch Linux distribution or a security sandbox.

GNU/Android does not guarantee compatibility with every Arch Linux ARM package.

The package tools do not provide transaction rollback, file ownership tracking, automatic uninstall or package hooks.

SHA-256 checks against mirror metadata do not replace independent package signature verification.

Do not overwrite a live glibc runtime or dynamic linker blindly; use an offline maintenance environment for such changes.

Root access is powerful. A private mount namespace does not isolate access to Android data or make untrusted programs safe.

Back up your module and important data before installing or updating packages.

## License and credits

The GNU/Android framework is licensed under the MIT License. Bundled third-party software remains subject to its respective licenses.

GNU/Android is an independent project and is not affiliated with Android, GNU, Arch Linux ARM, KernelSU or Magisk. Thanks to Arch Linux ARM and the open-source projects that make this framework possible.

Keep It Simple, Stupid.
Dual libc, one kernel, endless possibilities.
