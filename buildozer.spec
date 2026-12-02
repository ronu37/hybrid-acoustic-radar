
[app]
title = Hybrid Acoustic Radar
package.name = acousticradar
package.domain = org.forestpatrol
source.dir = .
source.include_exts = py,png,jpg,kv,atlas,csv
version = 1.0
requirements = python3,kivy==2.3.0,pyjnius,requests,urllib3,chardet,idna,certifi,openssl
orientation = portrait
fullscreen = 1

android.permissions = INTERNET,ACCESS_FINE_LOCATION,ACCESS_COARSE_LOCATION,RECORD_AUDIO,WRITE_EXTERNAL_STORAGE,READ_EXTERNAL_STORAGE
android.api = 33
android.minapi = 21
android.archs = arm64-v8a
p4a.branch = release-2024.01.21

[buildozer]
log_level = 2
warn_on_root = 1
