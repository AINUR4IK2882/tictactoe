[app]
title = Битва Героев
package.name = tictactoe
package.domain = com.example
p4a.branch = v2024.01.21
source.dir = .
source.include_exts = py,png,jpg,kv,atlas,wav

version = 0.1
requirements = python3,kivy

orientation = portrait
fullscreen = 0

android.permissions = INTERNET

android.api = 33
android.minapi = 21
android.ndk = 25b
android.archs = arm64-v8a, armeabi-v7a

[buildozer]
log_level = 2
warn_on_root = 1
