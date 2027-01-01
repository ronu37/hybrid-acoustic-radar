
[app]
title = Hybrid Acoustic Radar
package.name = acousticradar
package.domain = org.forestpatrol
source.dir = .
source.include_exts = py,png,jpg,kv,atlas,csv
version = 1.0
requirements = python3,kivy==2.3.0,plyer,mapview,requests,urllib3,chardet,idna,certifi,openssl
orientation = portrait
fullscreen = 1

android.permissions = INTERNET,ACCESS_FINE_LOCATION,ACCESS_COARSE_LOCATION,RECORD_AUDIO,WRITE_EXTERNAL_STORAGE,READ_EXTERNAL_STORAGE
android.api = 33
android.minapi = 21
android.ndk = 25c
android.build_tools_version = 33.0.2
android.accept_sdk_license = True
android.skip_update = True
android.sdk_path = /home/runner/.buildozer/android/platform/android-sdk
android.archs = arm64-v8a

[buildozer]
log_level = 2
warn_on_root = 1
