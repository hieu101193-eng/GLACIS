# -*- mode: python ; coding: utf-8 -*-
# GLACIS - ban 1 file (build_exe.bat). Toan bo cau hinh nam trong GLACIS_dir.spec.
ONEFILE = True
exec(open("GLACIS_dir.spec", encoding="utf-8").read())
