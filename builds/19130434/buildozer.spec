[app]
title = Генератор шуток
package.name = jokeapp
package.domain = org.jokes
source.dir = .
source.include_exts = py,png,jpg,kv,atlas
version = 1.0
requirements = python3,kivy

orientation = portrait
fullscreen = 0

android.archs = arm64-v8a
android.api = 33
android.minapi = 21
android.accept_sdk_license = True
android.permissions = 
android.ndk = 25b
android.sdk = 33

[buildozer]
log_level = 2
warn_on_root = 1
