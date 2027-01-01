# FORK-ONLY, runner copy only. The same small changes for both versions, on clean files.
set -e
E=.github/apple-evidence
git apply $E/xcode26.patch; python3 $E/xcode26_split.py; python3 .github/apple-sim/inject_hooks.py; python3 $E/hook.py
[ ! -f $E/UITest.swift ] || cp $E/UITest.swift AerioTVUITests/AerioTVUITests.swift
