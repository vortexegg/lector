#!/bin/zsh
# Builds the login-item spike's three test apps into build/, each signed ad hoc with its own
# bundle id so their Automation grants can't mix. Each one runs probe.py with the project's
# virtual environment's Python, and differs only in how Python is started:
#   LectorExec    the app's program is a shell script that replaces itself with Python (exec)
#   LectorChild   the app's program is a shell script that runs Python as a child and waits
#   LectorSpawn   the app's program is a small compiled launcher that spawns Python and waits
# Also writes a LaunchAgent plist per app into build/, for the owner to load by hand.
set -euo pipefail
here=${0:A:h}
repo=${here:h:h}
python=$repo/.venv/bin/python
probe=$here/probe.py
build=$here/build
rm -rf $build && mkdir -p $build

make_app() {  # name, bundle id
  local app=$build/$1.app
  mkdir -p $app/Contents/MacOS
  cat > $app/Contents/Info.plist <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>CFBundleIdentifier</key><string>$2</string>
  <key>CFBundleName</key><string>$1</string>
  <key>CFBundleExecutable</key><string>$1</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleVersion</key><string>1</string>
  <key>LSUIElement</key><true/>
  <key>NSAppleEventsUsageDescription</key><string>The spike sends Safari one Apple event to see whose name macOS asks in.</string>
</dict></plist>
EOF
  cat > $build/$2.plist <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>$2</string>
  <key>ProgramArguments</key><array><string>$app/Contents/MacOS/$1</string></array>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><false/>
  <key>ProcessType</key><string>Interactive</string>
  <key>LimitLoadToSessionType</key><string>Aqua</string>
  <key>AssociatedBundleIdentifiers</key><array><string>$2</string></array>
  <key>StandardErrorPath</key><string>$build/$1.err</string>
  <key>EnvironmentVariables</key><dict><key>LECTOR_SPIKE_START</key><string>launchd</string></dict>
</dict></plist>
EOF
}

make_app LectorExec local.lector.spike.exec
printf '#!/bin/sh\nexec "%s" "%s" exec\n' $python $probe > $build/LectorExec.app/Contents/MacOS/LectorExec

make_app LectorChild local.lector.spike.child
printf '#!/bin/sh\n"%s" "%s" child\n' $python $probe > $build/LectorChild.app/Contents/MacOS/LectorChild

make_launcher() {  # name, variant
  cat > $build/$1.c <<EOF
#include <spawn.h>
#include <sys/wait.h>
extern char **environ;
int main(void) {
  char *args[] = {"$python", "$probe", "$2", 0};
  pid_t pid; int status;
  if (posix_spawn(&pid, args[0], 0, 0, args, environ) != 0) return 1;
  waitpid(pid, &status, 0);
  return WIFEXITED(status) ? WEXITSTATUS(status) : 1;
}
EOF
  clang -O2 -o $build/$1.app/Contents/MacOS/$1 $build/$1.c
}

make_app LectorSpawn local.lector.spike.spawn
make_launcher LectorSpawn spawn

# LectorSpawn again under a bundle id nothing has granted, started only by launchd.
make_app LectorAgent local.lector.spike.agent
make_launcher LectorAgent agent

for name in LectorExec LectorChild LectorSpawn LectorAgent; do
  chmod +x $build/$name.app/Contents/MacOS/$name
  codesign --force --sign - $build/$name.app
  plutil -lint -s $build/$name.app/Contents/Info.plist
done
echo "Built $build: LectorExec.app, LectorChild.app, LectorSpawn.app, LectorAgent.app and a LaunchAgent plist for each."
