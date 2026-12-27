[app]
title = WiFi Movement Flow
package.name = wifimovementpy
package.domain = com.lota
source.dir = .
source.include_exts = py
version = 1.0
# bleak is desktop-only; Android uses pyjnius WifiManager instead
requirements = python3,kivy,pyjnius
orientation = portrait
fullscreen = 0
android.permissions = ACCESS_FINE_LOCATION,ACCESS_WIFI_STATE,CHANGE_WIFI_STATE,BLUETOOTH_SCAN,BLUETOOTH_CONNECT,INTERNET
android.api = 33
android.minapi = 24
android.ndk = 25b
android.archs = arm64-v8a
android.build_tools_version = 33.0.2
android.accept_sdk_license = True

[buildozer]
log_level = 2
warn_on_root = 1
