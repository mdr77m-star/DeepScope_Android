[app]
# DeepScope Android application
title = DeepScope
package.name = deepscope
package.domain = com.devahmed
source.dir = .
source.include_exts = py,kv,png,jpg,jpeg,atlas,txt,md,json,svg
source.exclude_dirs = .build-venv,bin,.git,__pycache__,tests
version = 1.0.0
requirements = python3,kivy==2.3.2,arabic-reshaper,python-bidi,certifi
orientation = portrait
fullscreen = 0
icon.filename = %(source.dir)s/assets/icon.png
presplash.filename = %(source.dir)s/assets/splash.png
presplash.color = #08111F

# Internet is required only for CT lookup and in-scope DNS/TLS checks.
android.permissions = INTERNET
p4a.branch = develop
android.api = 36
android.ndk = 28c
android.minapi = 24
android.archs = arm64-v8a, armeabi-v7a
android.accept_sdk_license = True
# The workflow preinstalls stable API-36 SDK packages. Do not let Buildozer
# attempt to install the latest prerelease Build Tools package automatically.
android.skip_update = True
android.allow_backup = False
android.enable_androidx = True

[buildozer]
log_level = 2
warn_on_root = 1
